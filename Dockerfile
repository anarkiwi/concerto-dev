FROM python:3.15-bookworm AS tools
WORKDIR /work
COPY tools.sh .
RUN ./tools.sh && rm -rf build/tools/prosystem/.git

FROM python:3.15-bookworm
WORKDIR /work
ENV OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY --from=tools /work/build build
COPY . .
CMD ["./check.sh"]
