FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir flask==3.0.3

# The Adwa CTF platform injects the real flag via FLAG/ADWA_FLAG/
# CHALLENGE_FLAG and/or /flag, /flag.txt, /app/flag.txt.  Do not bake it in.
COPY app.py system_prompt.txt ./
EXPOSE 8087
CMD ["python", "app.py"]
