# Selo CifutBR

Site com todos os selos que a [@CifutBR](https://x.com/CifutBR) dá no X para contratações, rumores e recomendações de jogadores.

**Endereço:** https://romeuv2.github.io/cifut-selos/

---

## Como atualizar o site (o dia a dia)

1. Atualize a sua planilha no Excel normalmente.
2. Salve como **CSV (separado por ponto e vírgula)**, ou como **.xlsx** com a aba **"Contratações"**.
3. No GitHub, abra a pasta **`planilha/`** e clique em **Add file → Upload files**.
4. Arraste a planilha nova e clique em **Commit changes**.
5. Pronto. Em 1 a 2 minutos o site está atualizado.

Para acompanhar, abra a aba **Actions** do repositório: bolinha amarela = gerando, verde = publicado, vermelha = deu erro (clique nela para ver o motivo).

> **Dica:** suba sempre com o **mesmo nome de arquivo**, assim o GitHub substitui a planilha antiga.
> Se ficarem duas planilhas na pasta, o site usa a enviada por último, e o relatório avisa.

### Colunas que a planilha precisa ter

| Coluna | Exemplo | Observação |
|---|---|---|
| Nome | Vitor Roque | |
| Time de origem | Bétis/Barcelona | Pode ter mais de um clube, separados por `/` |
| Time em questão | Palmeiras | |
| Selo | Ouro | Diamante, Ouro, Prata, Bronze, Sim (= Selo CifutBR) ou Não (= sem selo) |
| Janela | Primeira | Primeira ou Segunda |
| Ano | 2025 | |
| Link | https://x.com/CifutBR/status/… | Opcional, mas vale muito: aparece o botão "Ver post", a data real do post e a ordem fica sempre certa |

A ordem das colunas não importa, e colunas a mais são ignoradas. Linhas sem nome são puladas.
Dentro de um mesmo ano e janela, o site segue a ordem das linhas da planilha. As linhas **com link**
são colocadas na ordem da data real do post (o número no fim do link do X guarda a data e a hora),
então não tem problema se elas estiverem fora de ordem na planilha.

Depois de cada atualização, confira o **RELATORIO.md** (ele aparece no resumo da execução, em Actions):
ele avisa sobre linhas repetidas, selos não reconhecidos e linhas que estavam fora de ordem.

## Corrigir nomes escritos errado

Acento, maiúscula, hífen e espaços sobrando o site já corrige sozinho
("Atletico-MG", "Atlético MG" e "atlético mg" viram a mesma coisa).

Para **erros de digitação**, edite o arquivo **`planilha/correcoes.csv`** (abre no Excel ou direto no GitHub, no lápis ✏️):

```
tipo;errado;certo
jogador;Claudionho;Claudinho
clube;Shaktar;Shakhtar
diferente;Mayk;Mayke
```

- `jogador` / `clube`: troca o nome errado pelo certo.
- `diferente`: dois nomes parecidos que **não** são a mesma pessoa (o relatório para de perguntar).

Depois de cada atualização, o GitHub mostra um **relatório** na aba Actions (clique na execução mais recente):
nomes que ele juntou sozinho, nomes parecidos para conferir e qualquer coisa estranha na planilha.

## Mudar cores e textos

| O quê | Onde |
|---|---|
| Cores das medalhas | `scripts/medalhas.py` (tabela no começo) |
| Cores e visual do site | `estilo/site.css` (as cores ficam no começo: `--am` amarelo, `--vd` verde) |
| Textos das páginas | pasta `modelos/` (um arquivo por página) |
| Significado de cada selo | `scripts/atualizar.py`, na parte `EXPLICACAO` |

## Como o projeto funciona (para curiosos)

```
planilha/        ← a planilha e as correções (a única coisa que você mexe no dia a dia)
scripts/         ← o programa que lê a planilha e gera o site
  dados.py         lê e limpa a planilha
  atualizar.py     gera todas as páginas
  medalhas.py      desenho das medalhas
  cartoes.py       imagens de prévia que o X mostra ao colar um link
modelos/         ← os moldes das páginas (HTML)
estilo/          ← visual (CSS) e a busca/filtros (JavaScript)
.github/workflows/publicar.yml  ← a automação que gera e publica o site
```

O site é **estático**: o script gera todas as páginas prontas (uma por jogador, uma por clube e uma por janela) e o
GitHub Pages só entrega os arquivos. Por isso é grátis e rápido.

### Rodar no seu computador (opcional)

Precisa do [Python](https://www.python.org/downloads/) instalado. Na pasta do projeto:

```bash
pip install -r requirements.txt
python scripts/atualizar.py
python -m http.server 8000 --directory site
```

Depois abra http://localhost:8000 no navegador.

## Domínio próprio (opcional)

Para usar algo como `selocifut.com.br`: compre o domínio (Registro.br, ~R$ 40/ano), vá em
**Settings → Pages → Custom domain** no GitHub e siga as instruções. O site ajusta os links sozinho.

## Aparecer no Google (opcional, uma vez só)

O site gera sozinho um `sitemap.xml` (a lista de todas as páginas). Para o Google achar as páginas de
cada jogador mais rápido:

1. Entre em https://search.google.com/search-console e adicione o endereço do site
   (`https://romeuv2.github.io/cifut-selos/`, tipo "Prefixo do URL").
2. Na verificação, escolha **Tag HTML** e me mande a tag (ou coloque em `modelos/base.html`).
3. Em **Sitemaps**, envie `sitemap.xml`.
