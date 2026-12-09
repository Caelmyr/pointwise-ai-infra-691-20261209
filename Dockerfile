FROM python:3.11-slim
WORKDIR /station
COPY stack_indent stack_indent
COPY fixtures fixtures
ENTRYPOINT ["python", "-B", "-m", "stack_indent"]
CMD ["--archive", "/archive/shift.sqlite"]
