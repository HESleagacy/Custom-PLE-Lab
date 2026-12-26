# The container a solver works in: the kit's own task image, plus the tools the cases' file formats need (Word, Excel, DXF, PDF and IFC).
# It never holds a case. run_harness.py copies one case's inputs into a new container for every attempt.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends file jq poppler-utils unzip && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir openpyxl==3.1.5 python-docx==1.2.0 ezdxf==1.4.4 numpy==2.2.6 shapely==2.1.2 pillow==12.3.0 \
    pdfplumber==0.11.10 pymupdf==1.28.2 pypdfium2==5.13.0 ifcopenshell==0.8.5
RUN mkdir -p /app/out
WORKDIR /app
