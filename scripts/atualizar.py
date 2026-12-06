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
import os
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dados import carrega, ORDEM_SELOS, BRASILIA, _quando  # noqa: E402
from medalhas import NIVEIS, ORDEM, sprite  # noqa: E402
from cartoes import cartao  # noqa: E402
import marca  # noqa: E402

SITE = RAIZ / "site"
# Endereço público do site (usado nas prévias do X). Mude aqui se ligar um domínio próprio.
SITE_URL = os.environ.get("SITE_URL", "https://romeuv2.github.io/cifut-selos/").rstrip("/") + "/"
MENU = [("", "Início"), ("selos/", "Selos"), ("janelas/", "Janelas"), ("clubes/", "Clubes"), ("placar/", "Placar"), ("sobre/", "Sobre")]


def prepara_modelos(registros, atualizado):
    """Configura o Jinja (o 'preenchedor de moldes' das páginas)."""
    from jinja2 import Environment, FileSystemLoader, select_autoescape
    env = Environment(loader=FileSystemLoader(RAIZ / "modelos"),
                      autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    env.filters["groupby_janela"] = lambda posts: [
        (k, list(g)) for k, g in itertools.groupby(posts, key=lambda p: (p["ano"], p["janela"]))]
    env.filters["data_br"] = lambda d: f"{d[8:10]}/{d[5:7]}/{d[:4]}" if d else ""
    agora = datetime.now(BRASILIA)
    env.globals.update(niveis=NIVEIS, ordem=ORDEM, menu=MENU, sprite=sprite(), site_url=SITE_URL, imagem=None,
                       atualizado=atualizado.strftime("%d/%m/%Y"), versao=agora.strftime("%Y%m%d%H%M"))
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


def contagem_de(posts):
    """[(nivel, quantidade)] na ordem dos selos, só os que aparecem."""
    c = Counter(p["selo"] for p in posts)
    return [(nv, c[nv]) for nv in ORDEM + ["indefinido"] if c.get(nv)]


def melhor(posts):
    return min((p["selo"] for p in posts), key=lambda nv: ORDEM.index(nv) if nv in ORDEM else 99)


def plural(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def gera_jogadores(env, registros):
    por_jogador = {}
    for r in registros:
        por_jogador.setdefault(r["jogador_slug"], []).append(r)
    for slug_j, posts in por_jogador.items():
        ultimo = posts[-1]
        clubes = []
        for p in posts:
            for par in list(zip(p["origem"].split("/"), p["origem_slugs"])) + [(p["destino"], p["destino_slug"])]:
                if par[1] and par not in clubes:
                    clubes.append(par)
        anos = [p["ano"] for p in posts if p["ano"]]
        j = {"nome": ultimo["jogador"], "slug": slug_j, "n": len(posts), "selo": melhor(posts),
             "contagem": contagem_de(posts), "clubes": clubes, "anos": (min(anos), max(anos))}
        rota = f'{ultimo["origem"]} → {ultimo["destino"]}'
        janela = f'{ultimo["janela"]}ª janela de {ultimo["ano"]}'
        descricao = (f'{plural(j["n"], "selo", "selos")} da CifutBR. Último: {NIVEIS[ultimo["selo"]][3]}, '
                     f'{rota} ({janela}).')
        caminho = f"jogador/{slug_j}/"
        cartao(SITE / caminho / "previa.jpg", j["nome"], f'{plural(j["n"], "selo", "selos")} da CifutBR',
               f"Último: {rota} ({janela})", j["selo"], j["contagem"])
        pagina(env, "jogador.html", caminho, titulo=j["nome"], descricao=descricao,
               imagem=caminho + "previa.jpg", j=j, posts=posts)
    return len(por_jogador)


def gera_clubes(env, registros, clubes):
    for c in clubes:
        chegando = [r for r in registros if r["destino_slug"] == c["slug"]]
        saindo = [r for r in registros if c["slug"] in r["origem_slugs"]]
        todos = [r for r in registros if r in chegando or r in saindo]
        c = dict(c, n=len(todos), selo=melhor(todos), contagem=contagem_de(todos))
        caminho = f'clube/{c["slug"]}/'
        resumo = f'{len(chegando)} chegando, {len(saindo)} saindo'
        descricao = f'{plural(c["n"], "selo", "selos")} da CifutBR ligados ao {c["nome"]}: {resumo}.'
        cartao(SITE / caminho / "previa.jpg", c["nome"], f'{plural(c["n"], "selo", "selos")} da CifutBR',
               resumo.capitalize(), c["selo"], c["contagem"])
        pagina(env, "clube.html", caminho, titulo=c["nome"], descricao=descricao,
               imagem=caminho + "previa.jpg", c=c, chegando=list(reversed(chegando)), saindo=list(reversed(saindo)))
    return len(clubes)


EXPLICACAO = {
    "diamante": "Contratação excelente e bombástica, com muita repercussão.",
    "ouro": "Contratação excelente.",
    "prata": "Contratação boa.",
    "bronze": "Contratação regular.",
    "cifut": "Recebeu o Selo CifutBR, sem nível definido (usado nos primeiros posts de 2025).",
    "sem": "Contratação desnecessária.",
}


def nome_janela(ano, janela):
    return f"{janela}ª janela de {ano}"


def gera_janelas(env, registros):
    """Uma página para cada janela de transferências (janela/2026-1/) e o índice janelas/."""
    janelas = []
    for (ano, jn), grupo in itertools.groupby(registros, key=lambda r: (r["ano"], r["janela"])):
        if not ano or not jn:
            continue
        posts = list(grupo)
        chegadas = Counter((r["destino"], r["destino_slug"]) for r in posts if r["destino_slug"])
        janelas.append({
            "ano": ano, "janela": jn, "slug": f"{ano}-{jn}", "nome": nome_janela(ano, jn),
            "posts": posts, "n": len(posts), "contagem": contagem_de(posts), "selo": melhor(posts),
            "jogadores": len({r["jogador_slug"] for r in posts}),
            "destinos": [(nome, s, q) for (nome, s), q in chegadas.most_common(8)],
            "destaques": [r for r in reversed(posts) if r["selo"] == "diamante"][:6]
                         or [r for r in reversed(posts) if r["selo"] == "ouro"][:6],
        })
    for i, j in enumerate(janelas):
        j["anterior"] = janelas[i - 1] if i > 0 else None
        j["proxima"] = janelas[i + 1] if i + 1 < len(janelas) else None
        caminho = f'janela/{j["slug"]}/'
        resumo = ", ".join(f"{q} {NIVEIS[nv][3]}" for nv, q in j["contagem"][:3])
        cartao(SITE / caminho / "previa.jpg", j["nome"].capitalize(), f'{plural(j["n"], "selo", "selos")} da CifutBR',
               f'{plural(j["jogadores"], "jogador", "jogadores")}', j["selo"], j["contagem"])
        pagina(env, "janela.html", caminho, titulo=j["nome"].capitalize(), imagem=caminho + "previa.jpg",
               descricao=f'{plural(j["n"], "selo", "selos")} da CifutBR na {j["nome"]}: {resumo}.',
               jn=j, posts=list(reversed(j["posts"])))
    pagina(env, "janelas.html", "janelas/", titulo="Janelas de transferências", imagem="assets/compartilhar.jpg",
           descricao=f"Os selos da CifutBR separados por janela de transferências: {len(janelas)} janelas.",
           janelas=list(reversed(janelas)), maior=max(j["n"] for j in janelas))
    return janelas


def gera_extras(env, registros, jogadores, clubes, contagem, anos):
    """Páginas Selos, Clubes, Placar, Sobre e a de 'não encontrado'."""
    from dados import chave
    total = len(registros)
    anos_lista = sorted(set(anos))

    # Selos (lista com filtros)
    clubes_alfa = sorted(clubes, key=lambda c: chave(c["nome"]))
    pagina(env, "selos.html", "selos/", titulo="Todos os selos", total=total, anos=anos_lista,
           clubes_alfa=clubes_alfa, imagem="assets/compartilhar.jpg",
           descricao=f"Os {total} selos da CifutBR, com filtros por selo, time, ano e janela.")

    # Clubes
    lista = []
    for c in clubes:
        chegando = [r for r in registros if r["destino_slug"] == c["slug"]]
        saindo = [r for r in registros if c["slug"] in r["origem_slugs"]]
        todos = [r for r in registros if r["destino_slug"] == c["slug"] or c["slug"] in r["origem_slugs"]]
        lista.append(dict(c, chave=chave(c["nome"]), n=len(todos), chegando=len(chegando), saindo=len(saindo),
                          contagem=contagem_de(todos), contagem_chegando=contagem_de(chegando)))
    lista.sort(key=lambda c: (-c["n"], c["chave"]))
    pagina(env, "clubes.html", "clubes/", titulo="Clubes", clubes=lista, imagem="assets/compartilhar.jpg",
           descricao=f"{len(lista)} clubes nos selos da CifutBR.")

    # Placar
    por_janela = []
    for (ano, janela), grupo in itertools.groupby(registros, key=lambda r: (r["ano"], r["janela"])):
        g = list(grupo)
        linha = Counter(r["selo"] for r in g)
        por_janela.append(dict(linha, ano=ano, janela=janela, total=len(g)))
    cont = contagem_de(registros)
    for j in jogadores:
        j["contagem"] = contagem_de([r for r in registros if r["jogador_slug"] == j["slug"]])
    pagina(env, "placar.html", "placar/", titulo="Placar geral", imagem="assets/compartilhar.jpg",
           descricao=f"Quantos selos de cada tipo a CifutBR já deu: {total} no total.",
           total=total, n_jogadores=len(jogadores), n_clubes=len(clubes), anos=anos_lista,
           contagem=cont, maior=max(q for _, q in cont),
           contagem_completa=[(nv, contagem.get(nv, 0)) for nv in ORDEM],
           por_janela=por_janela,
           top_destinos=sorted(lista, key=lambda c: (-c["chegando"], c["chave"]))[:12],
           top_jogadores=sorted(jogadores, key=lambda j: (-j["n"], j["nome"]))[:12],
           diamantes=list(reversed([r for r in registros if r["selo"] == "diamante"])))

    # Sobre
    pagina(env, "sobre.html", "sobre/", titulo="Sobre os selos", explicacao=EXPLICACAO, imagem="assets/compartilhar.jpg",
           descricao="O que significa cada selo da CifutBR: Diamante, Ouro, Prata, Bronze, Selo CifutBR e Sem selo.")

    # Não encontrado (o GitHub Pages mostra site/404.html; os links precisam ser completos)
    html = env.get_template("404.html").render(r=SITE_URL, atual="404.html", titulo="Página não encontrada",
                                               descricao="Esse endereço não existe.")
    (SITE / "404.html").write_text(html, encoding="utf-8")


def gera_paginas(registros, atualizado):
    env = prepara_modelos(registros, atualizado)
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
    ultimo = registros[-1]
    atual = [r for r in registros if (r["ano"], r["janela"]) == (ultimo["ano"], ultimo["janela"])]
    janela_atual = {"nome": nome_janela(ultimo["ano"], ultimo["janela"]), "slug": f'{ultimo["ano"]}-{ultimo["janela"]}',
                    "n": len(atual), "contagem": contagem_de(atual),
                    "destaque": next((r for r in reversed(atual) if r["selo"] == "diamante"), None)}
    pagina(env, "inicio.html", "", titulo="Selo CifutBR", imagem="assets/compartilhar.jpg",
           descricao="Busque um jogador e veja todos os selos da CifutBR: contratações, rumores e recomendações.",
           mais_selos=sorted(jogadores, key=lambda j: (-j["n"], j["nome"]))[:8],
           contagem=contagem, total=len(registros), n_jogadores=len(jogadores),
           primeiro_ano=min(anos), ultimo_ano=max(anos), recentes=recentes,
           letreiro=list(reversed(registros[-24:])), janela_atual=janela_atual)

    gera_extras(env, registros, jogadores, clubes, contagem, anos)
    janelas = gera_janelas(env, registros)
    print(f"  {len(janelas)} páginas de janela")

    nj = gera_jogadores(env, registros)
    nc = gera_clubes(env, registros, clubes)
    print(f"  {nj} páginas de jogador e {nc} páginas de clube (com imagem de prévia)")


def gera_sitemap():
    """sitemap.xml + robots.txt: a lista de páginas que o Google usa para achar o site todo."""
    hoje = datetime.now(BRASILIA).strftime("%Y-%m-%d")
    urls = sorted(str(p.parent.relative_to(SITE)).replace(".", "") for p in SITE.rglob("index.html"))
    linhas = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        caminho = f"{u}/" if u else ""
        linhas.append(f"<url><loc>{SITE_URL}{caminho}</loc><lastmod>{hoje}</lastmod></url>")
    linhas.append("</urlset>")
    (SITE / "sitemap.xml").write_text("\n".join(linhas), encoding="utf-8")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n", encoding="utf-8")


def escreve_relatorio(registros, rel):
    L = [f"# Relatório da planilha\n",
         f"Gerado em {datetime.now():%d/%m/%Y %H:%M} a partir de **{rel['arquivo']}**.\n",
         f"- Registros válidos: **{rel['total']}**",
         f"- Linhas sem nome ignoradas: {rel['linhas_vazias']}",
         f"- Jogadores diferentes: {len({r['jogador_slug'] for r in registros})}",
         f"- Clubes diferentes: {len({s for r in registros for s in r['origem_slugs'] + [r['destino_slug']] if s})}",
         f"- Coluna \"Link do post\": {'encontrada' if rel['tem_coluna_post'] else 'ainda não existe (opcional)'}",
         f"- Selos com link do post: {rel['com_link']} de {rel['total']} "
         f"(com o link, o site mostra a data real do post e acerta a ordem sozinho)\n"]

    if rel["outras_planilhas"]:
        L.append(f"> ⚠ Há outras planilhas na pasta que foram ignoradas: {', '.join(rel['outras_planilhas'])}. "
                 "Usei a enviada por último. Pode apagar as antigas.\n")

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

    if rel["repetidos"]:
        L.append("## ⚠ Possíveis linhas repetidas\n")
        L.append("Mesmo jogador, mesma origem, mesmo destino e mesma janela em mais de uma linha. "
                 "Se for cópia sem querer, apague a linha repetida da planilha. Se forem dois posts diferentes, pode deixar.\n")
        for g in rel["repetidos"]:
            r = g[0]
            selos = sorted({NIVEIS[x["selo"]][3] for x in g})
            extra = f" — **selos diferentes: {' e '.join(selos)}**" if len(selos) > 1 else ""
            L.append(f"- {r['jogador']}, {r['origem']} → {r['destino']}, {r['janela']}ª janela de {r['ano']}: "
                     f"linhas {', '.join(str(x['id']) for x in g)}{extra}")
        L.append("")

    if rel["fora_de_ordem"]:
        L.append("## Linhas fora de ordem (já corrigido no site)\n")
        L.append("Pela data dos posts, estas linhas não estavam em ordem cronológica na planilha. "
                 "O site reordenou sozinho; não precisa fazer nada.\n")
        L.append("- Linhas " + ", ".join(map(str, rel["fora_de_ordem"])))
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
    marca.gera(SITE / "assets")
    pacote = {"gerado_em": datetime.now().strftime("%Y-%m-%d %H:%M"), "selos": registros}
    (saida / "selos.json").write_text(
        json.dumps(pacote, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tamanho = (saida / "selos.json").stat().st_size / 1024
    print(f"  site/dados/selos.json gravado ({tamanho:.0f} KB)")

    # "Atualizado em" = quando a planilha foi enviada (não quando o site foi refeito), no horário de Brasília
    atualizado = datetime.fromtimestamp(_quando(RAIZ / "planilha" / rel["arquivo"]), BRASILIA)
    gera_paginas(registros, atualizado)
    gera_sitemap()
    manifesto = {
        "name": "Selo CifutBR", "short_name": "Selo CifutBR", "lang": "pt-BR",
        "description": "Todos os selos da CifutBR: busque um jogador e veja cada selo.",
        "start_url": "./", "scope": "./", "display": "standalone",
        "background_color": "#070807", "theme_color": "#070807",
        "icons": [{"src": "assets/icone-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "assets/icone-512.png", "sizes": "512x512", "type": "image/png"}],
    }
    (SITE / "manifest.webmanifest").write_text(json.dumps(manifesto, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  páginas geradas em site/")

    escreve_relatorio(registros, rel)
    problemas = (len(rel["avisos"]) + sum(len(v) for v in rel["selos_estranhos"].values())
                 + len(rel["repetidos"]))
    print(f"  RELATORIO.md gravado ({problemas} itens para conferir)")
    print("Pronto.")


if __name__ == "__main__":
    main()
