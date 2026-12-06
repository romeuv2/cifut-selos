"""
Desenho das medalhas (SVG).

As 5 medalhas são geradas a partir desta tabela de cores. Para mudar o tom de uma
medalha, troque as cores aqui e rode o atualizar.py de novo.

Cada medalha tem: aro metálico, disco interno "afundado", pontilhado como de carimbo,
o binóculo da CIFUT em relevo e um reflexo de luz. O diamante ganha halo azul e brilhos.
"""

# nome: (claro, médio, escuro, nome bonito, significado)
NIVEIS = {
    "diamante": ("#f4fcff", "#8fd3ff", "#2a6fcf", "Diamante", "Excelente e bombástica"),
    "ouro":     ("#fff3b0", "#e2b52a", "#946405", "Ouro",     "Excelente"),
    "prata":    ("#ffffff", "#c8ced6", "#727c89", "Prata",    "Boa"),
    "bronze":   ("#f6c69b", "#c47a3f", "#713f1c", "Bronze",   "Regular"),
    "sem":      ("#ffaaa0", "#d93025", "#6e120d", "Sem selo", "Desnecessária"),
    "cifut":    ("#c9f7da", "#19b45a", "#0a5a2b", "Selo CifutBR", "Recebeu o selo, sem nível"),
    "indefinido": ("#c3c9cf", "#8f979f", "#59616a", "Indefinido", "Selo não informado na planilha"),
}
ORDEM = ["diamante", "ouro", "prata", "bronze", "cifut", "sem"]

# Binóculo (centro ~60,62). Corpo + duas lentes; os furos das lentes são pintados depois.
CORPO = "M41 68C41 55 46 47 54 47h4v8h4v-8h4c8 0 13 8 13 21z"
LENTES = ((50, 70, 10.5), (70, 70, 10.5))
FUROS = ((50, 70, 5.5), (70, 70, 5.5))


def _emblema(cor, deslocamento=0):
    d = deslocamento
    lentes = "".join(f'<circle cx="{x+d}" cy="{y+d}" r="{r}"/>' for x, y, r in LENTES)
    return f'<g fill="{cor}"><path transform="translate({d} {d})" d="{CORPO}"/>{lentes}</g>'


def medalha(nivel):
    claro, medio, escuro, *_ = NIVEIS[nivel]
    g = f"g-{nivel}"
    sem_brilho = nivel in ("sem", "indefinido")
    partes = [f'<symbol id="m-{nivel}" viewBox="0 0 120 120">']
    partes.append(f'''<linearGradient id="{g}-a" gradientUnits="userSpaceOnUse" x1="18" y1="10" x2="102" y2="110">
  <stop offset="0" stop-color="{claro}"/><stop offset=".5" stop-color="{medio}"/><stop offset="1" stop-color="{escuro}"/></linearGradient>
<linearGradient id="{g}-b" gradientUnits="userSpaceOnUse" x1="30" y1="22" x2="92" y2="100">
  <stop offset="0" stop-color="{escuro}"/><stop offset=".55" stop-color="{medio}"/><stop offset="1" stop-color="{claro}"/></linearGradient>''')

    if nivel == "diamante":
        partes.append('''<radialGradient id="g-diamante-h" cx="60" cy="60" r="60" gradientUnits="userSpaceOnUse">
  <stop offset=".72" stop-color="#7cc8ff" stop-opacity=".55"/><stop offset="1" stop-color="#7cc8ff" stop-opacity="0"/></radialGradient>
<circle cx="60" cy="60" r="60" fill="url(#g-diamante-h)"/>''')

    # aro + disco interno
    partes.append(f'<circle cx="60" cy="60" r="52" fill="url(#{g}-a)"/>')
    partes.append(f'<circle cx="60" cy="60" r="52" fill="none" stroke="{escuro}" stroke-width="1.5" opacity=".6"/>')
    partes.append(f'<circle cx="60" cy="60" r="41" fill="url(#{g}-b)"/>')
    partes.append(f'<circle cx="60" cy="60" r="41" fill="none" stroke="{escuro}" stroke-width="1.5" opacity=".55"/>')
    partes.append(f'<circle cx="60" cy="60" r="46.5" fill="none" stroke="{claro}" stroke-width="2" '
                  f'stroke-dasharray="1.5 4" stroke-linecap="round" opacity=".9"/>')
    # binóculo em relevo: sombra clara deslocada + corpo escuro + furos
    partes.append(_emblema(claro, 1.2))
    partes.append(_emblema(escuro))
    partes.append("".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#{g}-b)"/>' for x, y, r in FUROS))
    # reflexo
    if not sem_brilho:
        partes.append('<path d="M17 54A44 44 0 0 1 50 16" fill="none" stroke="#fff" stroke-width="4" '
                      'stroke-linecap="round" opacity=".55"/>')
    if nivel == "sem":
        partes.append(f'<path d="M30 90L90 30" stroke="{escuro}" stroke-width="5" stroke-linecap="round" opacity=".7"/>')
    if nivel == "indefinido":
        partes.append(f'<text x="60" y="104" text-anchor="middle" font-size="22" font-weight="700" '
                      f'font-family="sans-serif" fill="{escuro}">?</text>')
    if nivel == "diamante":
        estrela = "M0-9L2-2 9 0 2 2 0 9-2 2-9 0-2-2z"
        for i, (x, y, s) in enumerate(((22, 24, 1.1), (98, 30, .8), (92, 96, 1))):
            partes.append(f'<path class="brilho b{i}" transform="translate({x} {y}) scale({s})" d="{estrela}" fill="#fff"/>')
    partes.append("</symbol>")
    return "\n".join(partes)


def sprite():
    """O 'arquivo de figurinhas' com as 5 medalhas, colocado escondido em cada página.
    Depois, em qualquer lugar: <svg><use href="#m-ouro"/></svg>"""
    estilo = """<style>
.brilho{transform-box:fill-box;transform-origin:center;animation:brilha 2.4s ease-in-out infinite}
.b1{animation-delay:.8s}.b2{animation-delay:1.6s}
@keyframes brilha{0%,100%{opacity:.2}50%{opacity:1}}
@media (prefers-reduced-motion:reduce){.brilho{animation:none;opacity:.9}}
</style>"""
    simbolos = "\n".join(medalha(n) for n in NIVEIS)
    return f'<svg xmlns="http://www.w3.org/2000/svg" style="position:absolute;width:0;height:0" aria-hidden="true">{estilo}\n{simbolos}\n</svg>'
