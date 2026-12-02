import fitz
from pdf_engine.table_markdown import structured_table_page

def test_native_inner_table_geometry_keeps_prose_and_cells():
    with fitz.open() as doc:
        page=doc.new_page()
        page.draw_rect(fitz.Rect(30,30,550,600))
        page.draw_line((30,70),(550,70))
        page.insert_text((40,55),'總結',fontname='china-t',fontsize=10)
        page.insert_text((40,100),'若完成測試才可驗收。不得省略此條件。',fontname='china-t',fontsize=10)
        for x in [50,180,310,440]:page.draw_line((x,400),(x,490))
        for y in [400,430,460,490]:page.draw_line((50,y),(440,y))
        rows=[['設備','數量','條件'],['感測器','12','尚待驗證'],['伺服器','0','']]
        for r,row in enumerate(rows):
            for c,cell in enumerate(row):page.insert_text((55+c*130,420+r*30),cell,fontname='china-t',fontsize=10)
        page.insert_text((40,530),'表後備註須保留。',fontname='china-t',fontsize=10)
        text=structured_table_page(page)
        assert text is not None
        assert '不得省略此條件。' in text and '表後備註須保留。' in text
        assert '| 感測器 | 12 | 尚待驗證 |' in text
        assert '| 伺服器 | 0 |  |' in text


def test_native_merged_table_geometry_falls_back_without_inferred_values():
    with fitz.open() as doc:
        page=doc.new_page()
        for x in [50,450]:page.draw_line((x,100),(x,190))
        page.draw_line((250,130),(250,190))
        for y in [100,130,160,190]:page.draw_line((50,y),(450,y))
        for point,text in [((60,120),'合併標題'),((60,150),'甲'),((260,150),'乙'),((60,180),'丙'),((260,180),'丁')]:
            page.insert_text(point,text,fontname='china-t',fontsize=10)
        assert structured_table_page(page) is None


def test_pdf_cell_separate_punctuation_runs_follow_visual_order():
    with fitz.open() as doc:
        page=doc.new_page()
        for x in [50,200,400]:page.draw_line((x,100),(x,160))
        for y in [100,130,160]:page.draw_line((50,y),(400,y))
        for point,text in [((55,120),'項目'),((205,120),'數值'),((55,150),'甲')]:
            page.insert_text(point,text,fontname='china-t',fontsize=10)
        # Paint the comma last, after its neighbouring digits (PDF run order).
        page.insert_text((205,150),'60',fontsize=10)
        page.insert_text((220,150),'000',fontsize=10)
        page.insert_text((217,150),',',fontsize=10)
        text=structured_table_page(page)
        assert '| 甲 | 60,000 |' in text
