from io import BytesIO
from pathlib import Path
import unittest
from zipfile import ZipFile
from pypdf import PdfWriter

from documents import DocumentError,MAX_FILE,extract_resume_text
from recruitment import resume_name

SAMPLES=Path(__file__).resolve().parents[1]/"samples"


class DocumentTests(unittest.TestCase):
    def test_selectable_pdf(self):
        text=extract_resume_text("sample.pdf",(SAMPLES/"Java_API.pdf").read_bytes())
        self.assertIn("Spring Boot",text)

    def test_docx_paragraphs_and_tables(self):
        text=extract_resume_text("sample.docx",(SAMPLES/"Java_Graduate.docx").read_bytes())
        self.assertIn("Skills | Java, SQL",text)
        self.assertIn("library management",text)

    def test_image_only_and_encrypted_pdf(self):
        writer=PdfWriter()
        writer.add_blank_page(width=100,height=100)
        for encrypted in (False,True):
            if encrypted:
                writer.encrypt("sample-password")
            out=BytesIO()
            writer.write(out)
            with self.subTest(encrypted=encrypted),self.assertRaisesRegex(DocumentError,"unencrypted|selectable text"):
                extract_resume_text("blank.pdf",out.getvalue())

    def test_size_and_page_limits(self):
        for data in (b"x"*(MAX_FILE+1),b""):
            with self.assertRaises(DocumentError):
                extract_resume_text("sample.pdf",data)
        p=PdfWriter()
        for _ in range(41):
            p.add_blank_page(width=40,height=40)
        out=BytesIO()
        p.write(out)
        with self.assertRaisesRegex(DocumentError,"40 pages"):
            extract_resume_text("long.pdf",out.getvalue())

    def test_type_and_structure(self):
        out=BytesIO()
        with ZipFile(out,"w") as z:
            z.writestr("note.txt","Fictional document")
        for name,data in [("sample.docx",out.getvalue()),("sample.pdf",b"plain text"),("note.txt",b"abc")]:
            with self.subTest(name=name),self.assertRaises(DocumentError):
                extract_resume_text(name,data)

    def test_safe_filenames(self):
        self.assertEqual(resume_name("Folder\\My resume.PDF"),"My_resume.pdf")
        self.assertEqual(resume_name("अनुभव.docx"),"resume.docx")
        with self.assertRaises(DocumentError):
            resume_name("notes.txt")
