"""Experimentos automáticos: especificação YAML → execução em lote → acervo com relatório.

Saída em data/experiments/<nome>/:
    experimento.yaml      cópia da especificação usada
    experimento.json      manifesto (versões, imagens com sha256, variáveis)
    configuracoes.json    todas as configurações testadas (pipeline completo de cada uma)
    resultados.csv        uma linha por teste (configuração × imagem × seed)
    PARAMETROS.md         documento legível dos parâmetros do teste
    relatorio.html        relatório com gráficos (abre offline)
    imagens/<config>/     imagens geradas (JPEG/PNG), incluindo imagens/original/
"""
