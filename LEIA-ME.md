# Agregador de notícias – Notícias em Tribuna

Página de notícias que se atualiza sozinha e guarda um histórico dia a dia.

## Como funciona
- `fontes.json`: a lista de fontes (RSS) e as categorias. Para incluir uma fonte, copie um bloco e troque o endereço.
- `gerar.py`: busca as fontes, guarda cada notícia no dia em que foi publicada (`dados/AAAA-MM-DD.json`) e gera o site em `site/`.
- `site/index.html`: as notícias de hoje, com filtro por categoria.
- `site/dia/AAAA-MM-DD.html`: uma página por dia, com botões para o dia anterior e o seguinte.
- `site/arquivo.html`: todos os dias, do mais recente ao mais antigo.
- `reportagens/`: as reportagens semanais (tecnologia às segundas, Justiça às quartas). Ver `reportagens/COMO-FUNCIONA.md`. Viram `site/reportagens/` e aparecem em destaque na capa.
- `.github/workflows/atualizar.yml`: roda o `gerar.py` a cada 2 horas no GitHub, guarda o histórico e publica o site no GitHub Pages.

O histórico nunca é apagado. Cada notícia mostra título, um resumo curto, a fonte e o link para o texto original.

## Colocar no site do Wix
No editor do Wix: Adicionar > Incorporar código > Incorporar um site, e cole o endereço do GitHub Pages
(algo como `https://SEU-USUARIO.github.io/noticias/`). Substitui o "Agregador de Notícias" de exemplo da página Textos.

## Rodar no computador (opcional)
`python gerar.py` (precisa de Python 3.9 ou mais novo; não usa nenhuma biblioteca extra).
