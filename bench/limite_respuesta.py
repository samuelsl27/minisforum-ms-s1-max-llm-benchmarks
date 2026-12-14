"""Comprueba el límite de tokens por respuesta de un servidor (spec 012, informe §7).
python limite_respuesta.py <url/v1> <modelo> texto|herramienta|corta [json con campos extra]"""
import json,sys,time,urllib.request
url,modelo,modo=sys.argv[1:4]; extra=json.loads(sys.argv[4]) if len(sys.argv)>4 else {}
P={'texto':'Escribe en cifras todos los números enteros del 1 al 12000, separados por comas, sin saltarte ninguno, sin puntos suspensivos y sin comentarios.',
   'herramienta':'Guarda con la herramienta escribir_fichero un fichero numeros.txt que contenga todos los enteros del 1 al 12000 separados por comas, completo, sin abreviar.',
   'corta':'En una frase, ¿qué mide el RMR de Bieniawski?'}
b={'model':modelo,'messages':[{'role':'user','content':P[modo]}],'reasoning_effort':'low','stream':False,**extra}
if modo=='herramienta': b['tools']=[{'type':'function','function':{'name':'escribir_fichero','description':'Escribe un fichero','parameters':{'type':'object','properties':{'nombre':{'type':'string'},'contenido':{'type':'string'}},'required':['nombre','contenido']}}}]
t=time.time()
try:
    r=json.load(urllib.request.urlopen(urllib.request.Request(url+'/chat/completions',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=1500))
except urllib.error.HTTPError as e: print('HTTP',e.code,e.read()[:500]); sys.exit()
c=r['choices'][0]; m=c['message']; u=r['usage']
print(modo,extra,'| fin:',c['finish_reason'],'| tokens:',u['completion_tokens'],'| s:',round(time.time()-t),'| llamadas:',len(m.get('tool_calls') or []),'| final:',repr((m.get('content') or '')[-90:]))
