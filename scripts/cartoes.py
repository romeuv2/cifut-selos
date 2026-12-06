"""
Imagens de prévia (o "cartão" que o X mostra quando você cola um link do site).

Cada jogador e cada clube ganha uma imagem 1200x630 com: fundo preto, faixas amarelas
e verdes, a medalha do melhor selo, o nome e o resumo dos selos.
Usa só a biblioteca Pillow (pip install pillow).
"""
import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from medalhas import NIVEIS

FONTES = Path(__file__).resolve().parent / "fontes"
W, H = 1200, 630
PRETO, BRANCO, CINZA = (7, 8, 7), (243, 243, 239), (158, 163, 155)
AMARELO, VERDE = (245, 197, 24), (25, 180, 90)


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


@lru_cache(None)
def fonte(nome, tamanho, peso=None):
    f = ImageFont.truetype(str(FONTES / nome), tamanho)
    if peso:
        f.set_variation_by_name(peso)
    return f


def _gradiente(tam, claro, medio, escuro, invertido=False):
    """Quadrado com degradê diagonal (claro em cima à esquerda)."""
    g = Image.linear_gradient("L").rotate(45, expand=True, resample=Image.BICUBIC)
    m = g.width // 2
    g = g.crop((m - 128 // 1.42, m - 128 // 1.42, m + 128 // 1.42, m + 128 // 1.42)).resize((tam, tam))
    if invertido:
        g = ImageOps.invert(g)
    return ImageOps.colorize(g, black=claro, mid=medio, white=escuro)


def _bezier(p0, p1, p2, p3, n=12):
    return [tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * c + t ** 3 * d
                  for a, b, c, d in zip(p0, p1, p2, p3)) for t in (i / n for i in range(n + 1))]


def _binoculo():
    """Contorno do corpo do binóculo, no mesmo desenho do SVG (caixa 0..120)."""
    pts = _bezier((41, 68), (41, 55), (46, 47), (54, 47))
    pts += [(58, 47), (58, 55), (62, 55), (62, 47), (66, 47)]
    pts += _bezier((66, 47), (74, 47), (79, 55), (79, 68))
    return pts


@lru_cache(None)
def medalha(nivel, tam):
    """Desenha a medalha em alta resolução e reduz (bordas suaves)."""
    claro, medio, escuro = (_hex(c) for c in NIVEIS[nivel][:3])
    S = tam * 3
    k = S / 120  # escala da caixa 0..120 do SVG
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def translucido(desenho):
        """Desenha numa camada à parte e mistura (senão a transparência apaga o que está embaixo)."""
        nonlocal img, d
        camada = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        desenho(ImageDraw.Draw(camada))
        img = Image.alpha_composite(img, camada)
        d = ImageDraw.Draw(img)

    def circulo(r, cx=60, cy=60):
        return [(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k]

    if nivel == "diamante":
        for i in range(30):
            translucido(lambda c, i=i: c.ellipse(circulo(60 - i * 0.28), fill=(124, 200, 255, 7)))

    # aro e disco interno com degradê
    for r, inv in ((52, False), (41, True)):
        lado = int(2 * r * k)
        grad = _gradiente(lado, claro, medio, escuro, inv).convert("RGBA")
        mascara = Image.new("L", (lado, lado), 0)
        ImageDraw.Draw(mascara).ellipse([0, 0, lado - 1, lado - 1], fill=255)
        img.paste(grad, (int((60 - r) * k), int((60 - r) * k)), mascara)
    translucido(lambda c: (c.ellipse(circulo(52), outline=escuro + (150,), width=max(2, int(1.5 * k))),
                           c.ellipse(circulo(41), outline=escuro + (140,), width=max(2, int(1.5 * k)))))
    # pontilhado
    for i in range(72):
        a = i / 72 * 2 * math.pi
        x, y = 60 + 46.5 * math.cos(a), 60 + 46.5 * math.sin(a)
        d.ellipse(circulo(1.1, x, y), fill=claro + (230,))
    # binóculo em relevo
    corpo = _binoculo()
    for cor, dx in ((claro, 1.2), (escuro, 0)):
        d.polygon([((x + dx) * k, (y + dx) * k) for x, y in corpo], fill=cor)
        for cx in (50, 70):
            d.ellipse(circulo(10.5, cx + dx, 70 + dx), fill=cor)
    for cx in (50, 70):
        d.ellipse(circulo(5.5, cx, 70), fill=medio)
    # reflexo / risco / brilhos
    if nivel not in ("sem", "indefinido"):
        translucido(lambda c: c.arc(circulo(44), 197, 258, fill=(255, 255, 255, 150), width=int(4 * k)))
    if nivel == "sem":
        translucido(lambda c: c.line([(30 * k, 90 * k), (90 * k, 30 * k)], fill=escuro + (190,), width=int(5 * k)))
    if nivel == "diamante":
        for x, y, s in ((22, 24, 1.1), (98, 30, .8), (92, 96, 1)):
            pts = [(0, -9), (2, -2), (9, 0), (2, 2), (0, 9), (-2, 2), (-9, 0), (-2, -2)]
            d.polygon([((x + px * s) * k, (y + py * s) * k) for px, py in pts], fill=(255, 255, 255, 255))
    return img.resize((tam, tam), Image.LANCZOS)


@lru_cache(None)
def _logo():
    import marca
    return marca._arredonda(marca.logo_recortada(96), 16)


@lru_cache(None)
def _fundo_base():
    img = Image.new("RGB", (W, H), PRETO)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W // 2, 9], fill=AMARELO)
    d.rectangle([W // 2, 0, W, 9], fill=VERDE)
    # faixas diagonais no canto de baixo, à direita (longe do texto)
    for off, cor, larg in ((0, AMARELO, 14), (30, VERDE, 14), (110, AMARELO, 4), (124, VERDE, 4)):
        d.line([(820 + off, H + 20), (W + 20, 420 + off)], fill=cor, width=larg)
    return img


def _cabe(texto, nome_fonte, maximo, largura, peso=None, minimo=40):
    t = maximo
    while t > minimo and fonte(nome_fonte, t, peso).getlength(texto) > largura:
        t -= 4
    return fonte(nome_fonte, t, peso)


def cartao(caminho, titulo, linha1, linha2, nivel, contagem):
    """Gera o PNG. contagem = lista de (nivel, quantidade) para as bolinhas."""
    img = _fundo_base().copy()
    d = ImageDraw.Draw(img)
    m = medalha(nivel, 330)
    img.paste(m, (70, (H - 330) // 2 + 10), m)

    # logo da CIFUT Brasil no canto de cima, à direita
    logo = _logo()
    img.paste(logo, (W - 56 - logo.width, 44), logo)

    x, larg = 450, W - 450 - 60
    d.text((x, 112), "SELO CIFUTBR", font=fonte("Anton-Regular.ttf", 38), fill=AMARELO)
    f = _cabe(titulo, "Anton-Regular.ttf", 128, larg)
    d.text((x, 165), titulo, font=f, fill=BRANCO)
    y = d.textbbox((x, 165), titulo, font=f)[3] + 22
    d.rectangle([x, y, x + 110, y + 8], fill=AMARELO)
    d.rectangle([x + 66, y, x + 110, y + 8], fill=VERDE)
    y += 34
    d.text((x, y), linha1, font=_cabe(linha1, "Montserrat-Variable.ttf", 38, larg, "Bold", 24), fill=BRANCO)
    y += 54
    d.text((x, y), linha2, font=_cabe(linha2, "Montserrat-Variable.ttf", 30, larg, "Medium", 20), fill=CINZA)
    # bolinhas com a contagem de cada selo
    y += 64
    fx = fonte("Montserrat-Variable.ttf", 28, "Bold")
    for nv, q in contagem:
        mini = medalha(nv, 44)
        img.paste(mini, (int(x), int(y)), mini)
        d.text((x + 52, y + 6), str(q), font=fx, fill=BRANCO)
        x += 52 + fx.getlength(str(q)) + 30

    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    img.save(caminho, "JPEG", quality=84, optimize=True, progressive=True)
