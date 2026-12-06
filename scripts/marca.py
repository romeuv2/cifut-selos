"""
Logo da CIFUT Brasil.

A imagem original fica em marca/cifut-brasil.png. Este arquivo gera as versões que o site usa:
  logo.png         - logo do topo das páginas (binóculo + "CIFUT BRASIL")
  icone.png        - ícone da aba do navegador e da tela inicial do celular (só o binóculo)
  compartilhar.jpg - imagem que o X mostra ao compartilhar as páginas gerais
Para trocar a logo, substitua marca/cifut-brasil.png e rode o atualizar.py.
"""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ORIGINAL = Path(__file__).resolve().parent.parent / "marca" / "cifut-brasil.png"


@lru_cache(None)
def _original():
    return Image.open(ORIGINAL).convert("RGB")


def _caixa(img, ate_y=None):
    """Retângulo onde está o desenho (tudo que é diferente da cor do fundo)."""
    fundo = img.getpixel((5, 5))
    area = img if ate_y is None else img.crop((0, 0, img.width, ate_y))
    diferenca = ImageChops.difference(area, Image.new("RGB", area.size, fundo)).convert("L")
    return diferenca.point(lambda v: 255 if v > 20 else 0).getbbox(), fundo


def logo_recortada(altura):
    """Logo inteira (binóculo + texto) recortada com uma margem, na altura pedida."""
    img = _original()
    (x0, y0, x1, y1), _ = _caixa(img)
    margem = int((y1 - y0) * 0.09)
    corte = img.crop((x0 - margem, y0 - margem, x1 + margem, y1 + margem))
    largura = round(corte.width * altura / corte.height)
    return corte.resize((largura, altura), Image.LANCZOS)


def _arredonda(img, raio):
    mascara = Image.new("L", img.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, img.width - 1, img.height - 1], raio, fill=255)
    saida = img.convert("RGBA")
    saida.putalpha(mascara)
    return saida


def gera(pasta):
    """Grava logo.png, icone.png, icone-180.png e compartilhar.jpg na pasta (site/assets)."""
    pasta = Path(pasta)
    img = _original()

    # logo do topo (2x o tamanho exibido, para ficar nítida no celular)
    _arredonda(logo_recortada(150), 22).save(pasta / "logo.png", optimize=True)

    # ícone: só o binóculo, centralizado num quadrado amarelo
    (x0, y0, x1, y1), fundo = _caixa(img, ate_y=int(img.height * 0.62))
    binoculo = img.crop((x0, y0, x1, y1))
    lado = int(max(binoculo.size) * 1.18)
    quadrado = Image.new("RGB", (lado, lado), fundo)
    quadrado.paste(binoculo, ((lado - binoculo.width) // 2, (lado - binoculo.height) // 2))
    quadrado.resize((64, 64), Image.LANCZOS).save(pasta / "icone.png", optimize=True)
    for tam in (180, 192, 512):
        quadrado.resize((tam, tam), Image.LANCZOS).save(pasta / f"icone-{tam}.png", optimize=True)

    # imagem de compartilhamento 1200x630 (a arte inteira, centralizada)
    larga = img.resize((1200, round(img.height * 1200 / img.width)), Image.LANCZOS)
    topo = (larga.height - 630) // 2
    larga.crop((0, topo, 1200, topo + 630)).save(pasta / "compartilhar.jpg", quality=88, optimize=True)
