"""Малък генератор на PDF таблица за тестове (без външни библиотеки): мрежа от тънки черни правоъгълници + истински текст,
точно както PDF-ите от „Excel -> Print to PDF“, които чете app/services/pdf_import.py."""
X_EDGES = [20, 60, 300, 420, 540, 660, 740, 800]        # 7 колони: №, въпрос, a, b, c, d, верен отговор
ROW_H = 30
TOP = 560
BLUE = (0, 0.69, 0.94)


def _esc(text):
    return text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def make_pdf(rows, images=(), edges=None, thick_lines=(), extra_ops=()):
    """rows: списък от редове; ред = 7 клетки; клетка = текст или (текст, стил) със стил 'bold', 'blue' или 'blue-bold'.
    images: [(ред, колона)] — малка цветна картинка в тази клетка (0-базирани).
    edges: свои x на вертикалните линии (по подразбиране X_EDGES); thick_lines: номера на хоризонтални линии, нарисувани с дебелина 2 pt
    (както горната рамка на заглавния ред в реален PDF от Excel). extra_ops: още операции на съдържанието (напр. дребни картинки, чертежи)."""
    X_EDGES = edges or globals()['X_EDGES']
    n = len(rows)
    ops = ['0 g']
    for x in X_EDGES:
        ops.append(f'{x - 0.25} {TOP - n * ROW_H} 0.5 {n * ROW_H} re f')
    for i in range(n + 1):
        h = 2 if i in thick_lines else 0.5
        ops.append(f'{X_EDGES[0]} {TOP - i * ROW_H - h / 2} {X_EDGES[-1] - X_EDGES[0]} {h} re f')
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            text, style = cell if isinstance(cell, tuple) else (cell, None)
            if not text:
                continue
            font = 'F2' if style in ('bold', 'blue-bold') else 'F1'
            colour = '{} {} {} rg'.format(*BLUE) if style in ('blue', 'blue-bold') else '0 g'
            x, y = X_EDGES[c] + 4, TOP - r * ROW_H - ROW_H / 2 - 3
            ops.append(f'BT /{font} 8 Tf {colour} 1 0 0 1 {x} {y} Tm ({_esc(text)}) Tj ET')
    for r, c in images:
        x, y = X_EDGES[c] + 6, TOP - r * ROW_H - ROW_H + 4
        ops.append(f'q 30 0 0 20 {x} {y} cm /Im1 Do Q')
    ops.extend(extra_ops)
    stream = '\n'.join(ops).encode('latin-1')
    objs = [b'<< /Type /Catalog /Pages 2 0 R >>',
            b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
            b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 842 595] /Contents 4 0 R '
            b'/Resources << /Font << /F1 5 0 R /F2 6 0 R >> /XObject << /Im1 7 0 R >> >> >>',
            b'<< /Length %d >>\nstream\n' % len(stream) + stream + b'\nendstream',
            b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
            b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>',
            b'<< /Type /XObject /Subtype /Image /Width 2 /Height 2 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Length 12 >>\nstream\n'
            + bytes([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0]) + b'\nendstream']
    out, offsets = bytearray(b'%PDF-1.4\n'), []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += b'%d 0 obj\n' % i + body + b'\nendobj\n'
    xref = len(out)
    out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1)
    for off in offsets:
        out += b'%010d 00000 n \n' % off
    out += b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, xref)
    return bytes(out)


HEADER = [['', 'FUNCTION', 'CONTROLLING THE SHIP', '', '', '', ''],
          ['No', 'Question', 'answer (a)', 'answer (b)', 'answer (c)', 'answer (d)', 'Correct answer'],
          ['1', '2', '3', '4', '5', '6', '7']]


def question(number, text, answers, column='', styles=(None, None, None, None)):
    """Ред на въпрос: номер, текст, 4 отговора със стилове и стойност на колоната с верния отговор."""
    return [str(number), text] + [(a, s) if s else a for a, s in zip(answers, styles)] + [column]


CATEGORY_HEADER = [['', 'FUNCTION', '', '', '', '', ''],
                   ['No', 'Competence', 'Question', 'answer (a)', 'answer (b)', 'answer (c)', 'answer (d)']]


def category_question(number, category, text, answers, styles=(None, None, None, None)):
    """Ред на таблица с колона „Competence“ преди въпроса (слята за много редове — празна след първия)."""
    return [str(number), category, text] + [(a, s) if s else a for a, s in zip(answers, styles)]
