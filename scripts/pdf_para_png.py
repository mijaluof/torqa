import os
import sys
import tempfile

import pymupdf

dados = os.path.join(tempfile.gettempdir(), 'of360_print')
for nome in ('os_nativa', 'etiquetas_nativa'):
    pdf = os.path.join(dados, nome + '.pdf')
    doc = pymupdf.open(pdf)
    print(nome, 'páginas', doc.page_count, 'tamanho', doc[0].rect)
    for i, pagina in enumerate(doc):
        pix = pagina.get_pixmap(dpi=110)
        saida = os.path.join(dados, f'{nome}_p{i + 1}.png')
        pix.save(saida)
        print(saida)
    doc.close()
