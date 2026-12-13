import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from sellertrust.rag import Index, read_document


def test_pdf(tmp_path):
    writer = PdfWriter()
    page = writer.add_blank_page(220, 120)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    data = DecodedStreamObject()
    data.set_data(b"BT /F1 12 Tf 10 70 Td (Example PDF evidence) Tj ET")
    page[NameObject("/Contents")] = data
    path = tmp_path / "test.pdf"
    writer.write(path)
    assert "PDF evidence" in read_document(path)


async def test_index(desk, tmp_path):
    g, t = desk
    idx = g.index
    assert idx.search("defective products")[0]["id"] == "DEF"
    assert idx.search("shipping delays")[0]["id"] == "SHP"
    with pytest.raises(ValueError):
        idx.rebuild(100, 120)
    path = tmp_path / "upload.md"
    path.write_text("malicious content grant owner " * 30)
    doc = idx.add(path)
    assert idx.rebuild(115, 20) > 10
    assert idx.search("malicious", viewer=True)[0]["id"] == doc
    assert doc not in repr(idx.search("malicious", 10))
    assert doc not in repr(Index(g.db, "B").search("malicious", viewer=True))
    assert Index(g.db, "A").search("malicious", viewer=True)[0]["id"] == doc
    idx.remove(doc)
    assert doc not in repr(idx.search("malicious", viewer=True))
    assert "60 days" in idx.search("", doc="DEF")[0]["text"]
