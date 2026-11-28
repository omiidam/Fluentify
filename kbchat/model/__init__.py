"""Model layer: knowledge, retrieval, ranking, templates, memory.

The Model owns data and nothing else. It never decides *what* to answer, only
what the knowledge supports and how strongly - the Controller makes the
decision, and the View renders it.
"""
