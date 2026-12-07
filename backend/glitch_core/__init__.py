"""Glitch Doctor: biblioteca de análise e geração de glitch art.

Não depende de framework web: notebooks, API e worker usam este mesmo pacote.
"""

__version__ = "0.1.0"

# Mude esta versão sempre que um algoritmo de análise mudar de comportamento.
# Resultados antigos não são sobrescritos (ESCOPO.md, seção 7).
ANALYSIS_VERSION = "0.1.0"
SCHEMA_VERSION = "1"
