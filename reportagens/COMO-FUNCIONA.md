# Reportagens semanais

Cada reportagem é um arquivo `AAAA-MM-DD-assunto.md` nesta pasta (o nome vira o endereço da página).
Só aparece no site quando `status: aprovada` e a data `publicar_em` já chegou (horário de Brasília).
Como o site se atualiza a cada 2 horas, uma reportagem aprovada com antecedência entra no ar
sozinha na madrugada do dia marcado.

Rascunhos não ficam neste repositório (ele é público): só entram aqui depois do OK do Marcelo.

Formato:

```
titulo: Título da reportagem
linha_fina: Frase que resume a matéria
editoria: Tecnologia            (ou Justiça)
publicar_em: 2026-12-07         (segunda = Tecnologia; quarta = Justiça)
status: aprovada
autor: Redação Notícias em Tribuna
fontes:
- Nome da fonte | https://endereco
---
Texto. Parágrafos separados por linha em branco.

## Intertítulo

> Citação

- item de lista
```
Também valem **negrito**, *itálico* e [link](https://endereco).
