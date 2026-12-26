import requests
import time

while True:
  iTOKEN = 'SEU_TOKEN_AQUI'
  iURL = f'https://api.telegram.org/bot{iTOKEN}/getUpdates'
  iRESULT = requests.get(iURL)
  print(iRESULT.json())
  time.sleep(5)
