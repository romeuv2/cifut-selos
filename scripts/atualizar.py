"""
O comando que atualiza o site.

Uso (na pasta do projeto):
    python scripts/atualizar.py

O que ele faz:
  1. lê a planilha da pasta planilha/ e limpa os dados (scripts/dados.py)
  2. apaga e recria a pasta site/ (nunca edite site/ à mão)
  3. grava site/dados/selos.json e gera as páginas a partir de modelos/
  4. escreve RELATORIO.md com tudo que ele juntou ou achou estranho
"""
import itertools
import json
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dados import carrega, ORDEM_SELOS  # noqa: E402
from medalhas import NIVEIS, ORDEM, sprite  # noqa: E402

SITE = RAIZ / "site"
MENU = [("", "Início"), ("selos/", "Selos"), ("clubes/", "Clubes"), ("placar/", "Placar"), ("sobre/", "Sobre")]


def prepara_modelos(registros):
    """Configura o Jinja (o 'preenchedor de moldes' das páginas)."""
    from jinja2 import Environment, FileSystemLoader, select_autoescape
    env = Environment(loader=FileSystemLoader(RAIZ / "modelos"),
                      autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    env.filters["groupby_janela"] = lambda posts: [
        (k, list(g)) for k, g in itertools.groupby(posts, key=lambda p: (p["ano"], p["janela"]))]
    agora = datetime.now()
    env.globals.update(niveis=NIVEIS, ordem=ORDEM, menu=MENU, sprite=sprite(),
                       atualizado=agora.strftime("%d/%m/%Y"), versao=agora.strftime("%Y%m%d%H%M"))
    return env


def pagina(env, modelo, caminho, **dados):
    """Gera uma página. caminho = 'jogador/vitor-roque/' -> site/jogador/vitor-roque/index.html"""
    profundidade = caminho.strip("/").count("/") + 1 if caminho.strip("/") else 0
    html = env.get_template(modelo).render(r="../" * profundidade, atual=caminho, **dados)
    destino = SITE / caminho / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8")


def resumo_jogadores(registros):
    """Um resumo por jogador: nome, link, quantos selos, melhor selo, último destino."""
    jog = {}
    for r in registros:  # registros já estão em ordem cronológica
        j = jog.setdefault(r["jogador_slug"], {"nome": r["jogador"], "slug": r["jogador_slug"], "n": 0, "selo": "sem", "ultimo": ""})
        j["n"] += 1
        if r["selo"] in ORDEM and ORDEM.index(r["selo"]) < ORDEM.index(j["selo"]):
            j["selo"] = r["selo"]
        j["ultimo"] = r["destino"]
    return list(jog.values())


def resumo_clubes(registros):
    clu = {}
    for r in registros:
        nomes = list(zip(r["origem"].split("/"), r["origem_slugs"])) + [(r["destino"], r["destino_slug"])]
        vistos = set()
        for nome, s in nomes:
            if not s or s in vistos:
                continue
            vistos.add(s)
            c = clu.setdefault(s, {"nome": nome, "slug": s, "n": 0, "selo": "sem"})
            c["n"] += 1
            if r["selo"] in ORDEM and ORDEM.index(r["selo"]) < ORDEM.index(c["selo"]):
                c["selo"] = r["selo"]
    return list(clu.values())


def gera_paginas(registros):
    env = prepara_modelos(registros)
    jogadores = resumo_jogadores(registros)
    clubes = resumo_clubes(registros)

    # arquivo pequeno só para a busca: [nome, link, nº de selos, melhor selo, último destino]
    busca = {"jogadores": [[j["nome"], j["slug"], j["n"], j["selo"], j["ultimo"]] for j in jogadores],
             "clubes": [[c["nome"], c["slug"], c["n"], c["selo"], ""] for c in clubes]}
    (SITE / "dados" / "busca.json").write_text(
        json.dumps(busca, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # página inicial
    contagem = Counter(r["selo"] for r in registros)
    anos = [r["ano"] for r in registros if r["ano"]]
    recentes = list(reversed(registros[-12:]))
    pagina(env, "inicio.html", "", titulo="Selo CifutBR",
           descricao="Busque um jogador e veja todos os selos da CifutBR: contratações, rumores e recomendações.",
           mais_selos=sorted(jogadores, key=lambda j: (-j["n"], j["nome"]))[:8],
           contagem=contagem, total=len(registros), n_jogadores=len(jogadores),
           primeiro_ano=min(anos), ultimo_ano=max(anos), recentes=recentes)

    # guia visual (etapa 2) - página de teste
    exemplo = [dict(r) for r in registros if r["jogador_slug"] == "arthur"]
    if exemplo:
        exemplo[-1]["post"] = "https://x.com/CifutBR"  # só para mostrar o botão
    mistura = [r for r in registros if r["selo"] == "diamante"][:3] + [r for r in registros if r["selo"] == "cifut"][:2]
    mistura.sort(key=lambda r: (r["ano"], r["janela"], r["ordem"]))
    pagina(env, "guia.html", "guia-visual/", titulo="Guia visual", descricao="Medalhas e blocos do site.",
           exemplo=exemplo, exemplo_nome="Arthur", mistura=mistura)


def escreve_relatorio(registros, rel):
    L = [f"# Relatório da planilha\n",
         f"Gerado em {datetime.now():%d/%m/%Y %H:%M} a partir de **{rel['arquivo']}**.\n",
         f"- Registros válidos: **{rel['total']}**",
         f"- Linhas sem nome ignoradas: {rel['linhas_vazias']}",
         f"- Jogadores diferentes: {len({r['jogador_slug'] for r in registros})}",
         f"- Clubes diferentes: {len({s for r in registros for s in r['origem_slugs'] + [r['destino_slug']] if s})}",
         f"- Coluna \"Link do post\": {'encontrada' if rel['tem_coluna_post'] else 'ainda não existe (opcional)'}\n"]

    cont = Counter(r["selo"] for r in registros)
    L.append("## Selos\n")
    L += [f"- {s}: {cont.get(s, 0)}" for s in ORDEM_SELOS + ["indefinido"] if cont.get(s) or s != "indefinido"]
    L.append("")

    if rel["selos_estranhos"]:
        L.append("## ⚠ Selos que eu não reconheci\n")
        L.append("Estas linhas aparecem como \"indefinido\" no site até você dizer o que são "
                 "(em planilha/correcoes.csv, com tipo `selo`).\n")
        for texto, linhas in rel["selos_estranhos"].items():
            L.append(f"- \"{texto}\" em {len(linhas)} linhas: {', '.join(map(str, linhas))}")
        L.append("")

    if rel["avisos"]:
        L.append("## ⚠ Avisos\n")
        L += [f"- {a}" for a in rel["avisos"]]
        L.append("")

    for titulo, chave in (("Jogadores juntados automaticamente", "juntados_jogadores"),
                          ("Clubes juntados automaticamente", "juntados_clubes")):
        if rel[chave]:
            L.append(f"## {titulo}\n")
            L.append("Mesmo nome escrito de jeitos diferentes (acento, maiúscula, hífen, espaço). "
                     "Ficou valendo a grafia da esquerda.\n")
            for oficial, outros in sorted(rel[chave].items()):
                L.append(f"- **{oficial}** ← {', '.join(sorted(outros))}")
            L.append("")

    for titulo, chave in (("Jogadores parecidos (confira)", "parecidos_jogadores"),
                          ("Clubes parecidos (confira)", "parecidos_clubes")):
        if rel[chave]:
            L.append(f"## {titulo}\n")
            L.append("Não juntei estes porque podem ser coisas diferentes. Se forem o mesmo, "
                     "adicione uma linha em planilha/correcoes.csv.\n")
            L += [f"- {a}  ×  {b}" for a, b in rel[chave]]
            L.append("")

    (RAIZ / "RELATORIO.md").write_text("\n".join(L), encoding="utf-8")


def main():
    print("Lendo a planilha...")
    registros, rel = carrega(RAIZ / "planilha")
    print(f"  {rel['total']} registros de {rel['arquivo']}")

    if SITE.exists():
        shutil.rmtree(SITE)
    saida = SITE / "dados"
    saida.mkdir(parents=True, exist_ok=True)
    shutil.copytree(RAIZ / "estilo", SITE / "assets")
    pacote = {"gerado_em": datetime.now().strftime("%Y-%m-%d %H:%M"), "selos": registros}
    (saida / "selos.json").write_text(
        json.dumps(pacote, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tamanho = (saida / "selos.json").stat().st_size / 1024
    print(f"  site/dados/selos.json gravado ({tamanho:.0f} KB)")

    gera_paginas(registros)
    print(f"  páginas geradas em site/")

    escreve_relatorio(registros, rel)
    problemas = len(rel["avisos"]) + sum(len(v) for v in rel["selos_estranhos"].values())
    print(f"  RELATORIO.md gravado ({problemas} itens para conferir)")
    print("Pronto.")


if __name__ == "__main__":
    main()
