import io

from app import create_app
from app.extensions import db
from app.models import Material


def tiny_pdf(*lines) -> bytes:
    """Një PDF e vlefshme me një faqe dhe disa rreshta teksti."""
    text = "".join(f"({line}) Tj 0 -20 Td " for line in lines)
    stream = f"BT /F1 12 Tf 50 700 Td {text}ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n%s\nendobj\n" % (number, body))
    start = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    out.write(b"".join(b"%010d 00000 n \n" % offset for offset in offsets))
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, start))
    return out.getvalue()


def test_text_is_read_from_a_pdf_with_its_lines():
    app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False, "SECRET_KEY": "test-secret",
                      "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        db.create_all()
    client = app.test_client()
    client.post("/register", data={"full_name": "Student Test", "email": "s@example.com", "password": "strong-pass-123"})
    client.post("/subjects/new", data={"name": "A"})
    pdf = tiny_pdf("public class A {", "int x;")
    client.post("/subjects/1/materials", data={"title": "PDF", "pdf_file": (io.BytesIO(pdf), "a.pdf")},
                content_type="multipart/form-data")
    with app.app_context():
        assert db.session.get(Material, 1).content.split("\n") == ["public class A {", "int x;"]
