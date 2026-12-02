#From a small computer that already has Python 3.14.7
FROM python:3.14.7

#Working directory is app
WORKDIR /app

#Install the packages first (Docker caches this step)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

#Copy the code
COPY . .

#Start the API (0.0.0.0 reachable from outside computer)
CMD [ "uvicorn" , "main:app" , "--host" , "0.0.0.0","--port" ,"8000"]

