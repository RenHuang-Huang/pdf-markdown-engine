"""Preserve native PDF cell geometry before Markdown layout flattening.

No domain vocabulary or inferred merged-cell values. Pages with ambiguous
geometry retain the normal extractor path instead of guessing coordinates.
"""


def structured_table_page(page):
    import fitz

    raw=page.get_text('rawdict',flags=fitz.TEXTFLAGS_RAWDICT | fitz.TEXT_INHIBIT_SPACES)
    characters=[]
    for block in raw['blocks']:
        for line in block.get('lines',[]):
            for span in line.get('spans',[]):
                for char in span.get('chars',[]):
                    box=fitz.Rect(char['bbox'])
                    characters.append((char,fitz.Point((box.x0+box.x1)/2,(box.y0+box.y1)/2),span['size']))

    def cell_text(bounds):
        rect=fitz.Rect(bounds)
        glyphs=[(char,size) for char,centre,size in characters if centre in rect]
        lines=[]
        # PDF producers sometimes place punctuation in a separate text run.
        # Group by baseline, then x position; never guess or reformat numbers.
        for char,size in sorted(glyphs,key=lambda entry:(entry[0]['origin'][1],entry[0]['origin'][0])):
            baseline=char['origin'][1]
            target=next((line for line in lines if abs(line[0]-baseline)<=min(size,line[1])*0.2),None)
            if target is None:
                target=[baseline,size,[]]; lines.append(target)
            target[2].append(char)
        return '\n'.join(''.join(c['c'] for c in sorted(line[2],key=lambda c:c['origin'][0])).strip() for line in lines).strip()

    tables=[]
    for table in page.find_tables(strategy='lines').tables:
        rows=[[None if bounds is None else cell_text(bounds) for bounds in row.cells] for row in table.rows]
        if table.row_count<2 or table.col_count<2:
            continue
        # None denotes a merged/missing geometric cell, unlike an empty cell.
        if any(len(row)!=table.col_count or any(c is None for c in row) for row in rows):
            return None
        if not any(rows[0][1:]):
            continue
        rect=fitz.Rect(table.bbox)
        if any(rect.intersects(existing[0]) for existing in tables):
            return None
        tables.append((rect,rows))
    if not tables:
        return None

    def cell(value):
        return value.replace('\\','\\\\').replace('|',r'\|').replace('`',r'\`').replace('\n','<br>')

    events=[]
    for rect,rows in tables:
        rendered=['| '+' | '.join(cell(c) for c in row)+' |' for row in rows]
        rendered.insert(1,'| '+' | '.join(['---']*len(rows[0]))+' |')
        events.append((rect.y0,rect.x0,'\n\n'+'\n'.join(rendered)+'\n\n'))
    # Retain every text character outside confirmed table rectangles. A PDF
    # text block can span both prose and the table, so block-level removal is
    # unsafe. Character centres also tolerate glyph boxes crossing cell edges.
    for block in raw['blocks']:
        for line in block.get('lines',[]):
            chars=[]
            for span in line.get('spans',[]):
                for char in span.get('chars',[]):
                    box=fitz.Rect(char['bbox'])
                    centre=fitz.Point((box.x0+box.x1)/2,(box.y0+box.y1)/2)
                    if not any(centre in rect for rect,_ in tables):chars.append(char['c'])
            text=''.join(chars).strip()
            if text:events.append((line['bbox'][1],line['bbox'][0],text))
    return '\n'.join(event[2] for event in sorted(events,key=lambda event:(event[0],event[1])))
