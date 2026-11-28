"""Controller layer: normalize, classify, extract, route, log.

Everything that decides *what to do* lives here. The Controller may read the
Model's results and the View's formatting, but it never assembles an answer
itself - if the knowledge does not support a reply, the Controller's job is the
fallback ladder, not invention.
"""
