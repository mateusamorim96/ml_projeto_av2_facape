# Imagem só para compilar artigo e slides (pdflatex + bibtex + beamer)
FROM debian:12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      make latexmk texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended \
      texlive-lang-portuguese texlive-science \
    && rm -rf /var/lib/apt/lists/*
