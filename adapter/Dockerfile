# The container a solver works in: the kit's own task image, plus the packages the briefs' file formats need.
# It never holds a case. run_harness.py copies one case's inputs into a new container for every attempt.
FROM python:3.12-slim
RUN pip install --no-cache-dir openpyxl==3.1.5 python-docx==1.2.0
RUN mkdir -p /app/out
WORKDIR /app
