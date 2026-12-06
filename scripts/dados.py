"""
Leitura e limpeza da planilha de selos.

Este arquivo faz uma coisa só: transformar a planilha (bagunçada, feita por gente)
numa lista de registros limpos e padronizados. Quem chama isto é o atualizar.py.
"""
import csv
import difflib
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

BRASILIA = ZoneInfo("America/Sao_Paulo")

ABA = "Contratações"

# Como cada texto da coluna "Selo" vira um dos 5 níveis.
# Se aparecer algo fora desta lista, o relatório avisa.
SELOS = {
    "diamante": "diamante",
    "ouro": "ouro",
    "prata": "prata",
    "bronze": "bronze",
    "sim": "cifut",     # "Sim" na planilha = tem o Selo CifutBR, sem nível
    "nao": "sem",       # "Não" na planilha = sem selo
    "sem": "sem",
    "sem selo": "sem",
}
ORDEM_SELOS = ["diamante", "ouro", "prata", "bronze", "cifut", "sem"]


# ---------- pequenas ferramentas de texto ----------

def limpa(texto):
    """Tira espaços sobrando no começo, no fim e repetidos no meio."""
    return re.sub(r"\s+", " ", str(texto or "")).strip()


def sem_acento(texto):
    nfd = unicodedata.normalize("NFD", texto)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn")


def chave(texto):
    """Forma 'comparável' de um nome: sem acento, minúscula, sem espaço/hífen/ponto.
    'Atlético-GO', 'Atletico GO' e 'Atlético Go' viram todos 'atleticogo'."""
    return re.sub(r"[\s\-\.'’]", "", sem_acento(texto).lower())


def slug(texto):
    """Nome para usar no link: 'Sérgio Oliveira' -> 'sergio-oliveira'."""
    s = sem_acento(texto).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "sem-nome"


def data_do_post(link):
    """O número no fim do link de um post do X guarda o momento exato da publicação.
    'https://x.com/CifutBR/status/2128868249550913867' -> 04/12/2026 12:05 (horário de Brasília)."""
    m = re.search(r"/status(?:es)?/(\d{15,20})", link or "")
    if not m:
        return None
    milissegundos = (int(m.group(1)) >> 22) + 1288834974657
    return datetime.fromtimestamp(milissegundos / 1000, timezone.utc).astimezone(BRASILIA)


# ---------- leitura (Excel ou CSV) ----------

def _quando(arquivo):
    """Momento em que o arquivo foi enviado ao GitHub (ou modificado, se não estiver no git)."""
    import subprocess
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%ct", "--", arquivo.name],
                           cwd=arquivo.parent, capture_output=True, text=True, timeout=20)
        if r.stdout.strip():
            return int(r.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return int(arquivo.stat().st_mtime)


def acha_planilha(pasta):
    """Procura a planilha na pasta (.xlsx ou .csv). Se houver mais de uma, usa a enviada por último."""
    pasta = Path(pasta)
    arquivos = [p for p in pasta.iterdir()
                if p.suffix.lower() in (".xlsx", ".csv") and p.name != "correcoes.csv" and not p.name.startswith("~$")]
    if not arquivos:
        raise SystemExit(f"Nenhuma planilha (.xlsx ou .csv) encontrada em {pasta}/")
    return max(arquivos, key=lambda p: (_quando(p), p.suffix.lower() == ".xlsx", p.name))


def le_linhas(arquivo):
    """Devolve a planilha como lista de linhas (cada linha = lista de textos)."""
    arquivo = Path(arquivo)
    if arquivo.suffix.lower() == ".xlsx":
        import openpyxl
        livro = openpyxl.load_workbook(arquivo, read_only=True, data_only=True)
        if ABA not in livro.sheetnames:
            raise SystemExit(f'A aba "{ABA}" não existe. Abas encontradas: {livro.sheetnames}')
        return [["" if v is None else str(v) for v in linha]
                for linha in livro[ABA].iter_rows(values_only=True)]

    bruto = arquivo.read_bytes()
    for codificacao in ("utf-8-sig", "cp1252"):
        try:
            texto = bruto.decode(codificacao)
            break
        except UnicodeDecodeError:
            continue
    separador = ";" if texto.count(";") > texto.count(",") else ","
    return list(csv.reader(texto.splitlines(), delimiter=separador))


def acha_cabecalho(linhas):
    """Acha a linha que tem 'Nome' e descobre em que coluna está cada campo."""
    for i, linha in enumerate(linhas):
        nomes = [chave(c) for c in linha]
        if "nome" in nomes:
            def col(*opcoes):
                for o in opcoes:
                    for j, n in enumerate(nomes):
                        if n.startswith(o):
                            return j
                return None
            colunas = {
                "nome": col("nome"),
                "origem": col("timedeorigem", "origem"),
                "destino": col("timeemquestao", "destino"),
                "selo": col("selo"),
                "janela": col("janela"),
                "ano": col("ano"),
                "post": col("linkdopost", "link", "post"),
            }
            faltando = [k for k, v in colunas.items() if v is None and k != "post"]
            if faltando:
                raise SystemExit(f"Colunas não encontradas na planilha: {faltando}")
            return i, colunas
    raise SystemExit('Não achei a linha de cabeçalho (com a coluna "Nome").')


# ---------- correções manuais ----------

def le_correcoes(arquivo):
    """correcoes.csv: tipo;errado;certo  (tipo = jogador, clube ou selo)."""
    correcoes = {"jogador": {}, "clube": {}, "selo": {}, "diferente": set()}
    arquivo = Path(arquivo)
    if not arquivo.exists():
        return correcoes
    for linha in le_linhas(arquivo)[1:]:
        if len(linha) < 3 or not limpa(linha[0]) or limpa(linha[0]).startswith("#"):
            continue
        tipo, errado, certo = (limpa(x) for x in linha[:3])
        tipo = chave(tipo)
        if tipo == "diferente" and errado and certo:
            correcoes["diferente"].add(frozenset((chave(errado), chave(certo))))
        elif tipo in correcoes and errado and certo:
            correcoes[tipo][chave(errado)] = certo
    return correcoes


# ---------- escolher a grafia "oficial" ----------

def escolhe_grafia(variantes):
    """Entre várias grafias do mesmo nome, escolhe a melhor:
    a que tem acentos (Criciúma > Criciuma); depois a mais usada;
    depois a que tem mais iniciais/letras maiúsculas (PAOK > Paok)."""
    def nota(item):
        texto, vezes = item
        acentos = sum(1 for c in texto if c != sem_acento(c))
        iniciais = sum(1 for p in texto.split() if p[:1].isupper())
        maiusculas = sum(1 for c in texto if c.isupper())
        return (acentos, vezes, iniciais, maiusculas, texto)
    return max(variantes.items(), key=nota)[0]


def unifica(textos, correcoes):
    """Recebe todos os textos de uma coluna e devolve:
    - mapa: texto original -> grafia oficial
    - juntados: lista de grupos que foram unificados (para o relatório)"""
    grupos = defaultdict(Counter)
    for t in textos:
        if not t:
            continue
        certo = correcoes.get(chave(t), t)
        grupos[chave(certo)][certo] += 1
    oficial = {k: escolhe_grafia(v) for k, v in grupos.items()}
    mapa = {}
    for t in set(textos):
        if t:
            mapa[t] = oficial[chave(correcoes.get(chave(t), t))]
    juntados = defaultdict(set)
    for t, o in mapa.items():
        if t != o:
            juntados[o].add(t)
    return mapa, juntados


def parecidos(nomes, diferentes=frozenset(), corte=0.88):
    """Pares de nomes diferentes mas muito parecidos (possível erro de digitação)."""
    lista = sorted(set(nomes))
    chaves = [chave(n) for n in lista]
    pares = []
    for i in range(len(lista)):
        for j in range(i + 1, len(lista)):
            a, b = chaves[i], chaves[j]
            if abs(len(a) - len(b)) > 3 or frozenset((a, b)) in diferentes:
                continue
            m = difflib.SequenceMatcher(None, a, b)
            if m.real_quick_ratio() >= corte and m.quick_ratio() >= corte and m.ratio() >= corte:
                pares.append((lista[i], lista[j]))
    return pares


# ---------- ordem cronológica ----------

def ordena(registros):
    """Ordena por ano e janela. Dentro da janela, vale a ordem das linhas da planilha,
    MAS as linhas que têm link do post são reordenadas pela data real do post
    (ocupando os mesmos lugares que já ocupavam). Assim um bloco digitado
    'do mais novo para o mais antigo' não bagunça o site.
    Devolve (registros em ordem, lista de linhas que estavam fora de ordem)."""
    por_janela = defaultdict(list)
    for r in sorted(registros, key=lambda r: r["ordem"]):
        por_janela[(r["ano"] or 0, r["janela"] or 0)].append(r)
    saida, fora = [], []
    for k in sorted(por_janela):
        grupo = por_janela[k]
        lugares = [i for i, r in enumerate(grupo) if r["data"]]
        datados = sorted((grupo[i] for i in lugares), key=lambda r: (r["data"], r["ordem"]))
        for i, r in zip(lugares, datados):
            if grupo[i] is not r:
                fora.append(r["id"])
            grupo[i] = r
        saida += grupo
    for n, r in enumerate(saida):
        r["ordem"] = n
    return saida, sorted(fora)


# ---------- o principal ----------

def carrega(pasta_planilha):
    """Lê a planilha, limpa tudo e devolve (registros, relatorio)."""
    pasta = Path(pasta_planilha)
    arquivo = acha_planilha(pasta)
    correcoes = le_correcoes(pasta / "correcoes.csv")
    linhas = le_linhas(arquivo)
    i_cab, c = acha_cabecalho(linhas)

    def pega(linha, campo):
        j = c.get(campo)
        return limpa(linha[j]) if j is not None and j < len(linha) else ""

    brutos, avisos, vazias = [], [], 0
    for n, linha in enumerate(linhas[i_cab + 1:], start=i_cab + 2):
        nome = pega(linha, "nome")
        if not nome:
            vazias += 1
            continue
        brutos.append({k: pega(linha, k) for k in c} | {"linha": n})

    # Unifica grafias de jogadores e de clubes (cada parte de "Bétis/Barcelona" conta)
    mapa_j, juntados_j = unifica([b["nome"] for b in brutos], correcoes["jogador"])
    partes = []
    for b in brutos:
        partes += [limpa(p) for p in b["origem"].split("/")] + [b["destino"]]
    mapa_c, juntados_c = unifica(partes, correcoes["clube"])

    registros = []
    selos_estranhos = defaultdict(list)
    for b in brutos:
        # selo
        texto_selo = correcoes["selo"].get(chave(b["selo"]), b["selo"])
        selo = SELOS.get(sem_acento(texto_selo).lower())
        if selo is None:
            selos_estranhos[b["selo"]].append(b["linha"])
            selo = "indefinido"
        # janela e ano
        jn = chave(b["janela"])
        janela = 1 if jn.startswith("primeira") or jn == "1" else 2 if jn.startswith("segunda") or jn == "2" else None
        if janela is None:
            avisos.append(f'Linha {b["linha"]}: janela estranha: "{b["janela"]}"')
        try:
            ano = int(float(b["ano"]))
        except ValueError:
            ano = None
            avisos.append(f'Linha {b["linha"]}: ano estranho: "{b["ano"]}"')
        # clubes
        origens = [mapa_c[limpa(p)] for p in b["origem"].split("/") if limpa(p)]
        destino = mapa_c.get(b["destino"], b["destino"])
        if not origens:
            avisos.append(f'Linha {b["linha"]}: sem time de origem')
        if not destino:
            avisos.append(f'Linha {b["linha"]}: sem time em questão')
        post = b.get("post", "")
        if post and not post.startswith("http"):
            avisos.append(f'Linha {b["linha"]}: link do post não parece um link: "{post}"')
            post = ""
        quando = data_do_post(post)
        if post and not quando:
            avisos.append(f'Linha {b["linha"]}: não consegui ler a data do link (é um link de post do X?): "{post}"')

        nome = mapa_j[b["nome"]]
        registros.append({
            "id": b["linha"],
            "jogador": nome,
            "jogador_slug": slug(nome),
            "origem": "/".join(origens),
            "origem_slugs": [slug(o) for o in origens],
            "destino": destino,
            "destino_slug": slug(destino) if destino else "",
            "selo": selo,
            "janela": janela,
            "ano": ano,
            "ordem": b["linha"],
            "post": post or None,
            "data": quando.strftime("%Y-%m-%d %H:%M") if quando else None,
        })

    registros, fora_de_ordem = ordena(registros)

    # Dois nomes diferentes que viram o mesmo link? (raro, mas avisa)
    for campo_nome, campo_slug in (("jogador", "jogador_slug"),):
        por_slug = defaultdict(set)
        for r in registros:
            por_slug[r[campo_slug]].add(r[campo_nome])
        for s, nomes in por_slug.items():
            if len(nomes) > 1:
                avisos.append(f"Nomes diferentes com o mesmo link /{s}: {sorted(nomes)}")

    # Mesmo jogador, mesma rota e mesma janela em mais de uma linha (cópia sem querer?)
    grupos = defaultdict(list)
    for r in registros:
        grupos[(r["jogador_slug"], r["origem"], r["destino_slug"], r["ano"], r["janela"])].append(r)
    repetidos = [sorted(g, key=lambda r: r["id"]) for g in grupos.values() if len(g) > 1]
    repetidos.sort(key=lambda g: g[0]["id"])

    relatorio = {
        "arquivo": arquivo.name,
        "outras_planilhas": sorted(p.name for p in pasta.iterdir()
                                   if p.suffix.lower() in (".xlsx", ".csv") and p.name not in ("correcoes.csv", arquivo.name)),
        "linhas_vazias": vazias,
        "total": len(registros),
        "juntados_jogadores": juntados_j,
        "juntados_clubes": juntados_c,
        "parecidos_jogadores": parecidos(mapa_j.values(), correcoes["diferente"]),
        "parecidos_clubes": parecidos(mapa_c.values(), correcoes["diferente"]),
        "selos_estranhos": selos_estranhos,
        "avisos": avisos,
        "tem_coluna_post": c.get("post") is not None,
        "com_link": sum(1 for r in registros if r["post"]),
        "repetidos": repetidos,
        "fora_de_ordem": fora_de_ordem,
    }
    return registros, relatorio
