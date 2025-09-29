from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.utils import timezone
import json
import requests
from django.conf import settings
from usuarios.models import Gasto, Usuario  # Ajusta si tu app principal se llama diferente

VERIFY_TOKEN = "cashtrack_verify"

@csrf_exempt
def whatsapp_webhook(request):
    if request.method == 'GET':
        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")

        if mode == "subscribe" and token == VERIFY_TOKEN:
            return JsonResponse(data=int(challenge), safe=False)
        else:
            return JsonResponse({}, status=403)

    if request.method == 'POST':
        data = json.loads(request.body)
        try:
            entry = data["entry"][0]
            changes = entry["changes"][0]
            value = changes["value"]
            messages = value.get("messages", [])

            if messages:
                message = messages[0]
                numero = message["from"]
                texto = message["text"]["body"]

                respuesta = manejar_mensaje(numero, texto)
                enviar_mensaje(numero, respuesta)

        except Exception as e:
            print(f"Error procesando mensaje: {e}")

        return JsonResponse({"status": "received"}, status=200)


def manejar_mensaje(numero, texto):
    texto = texto.lower().strip()

    if texto.startswith("gasto"):
        partes = texto.split(" ", 2)
        if len(partes) < 3:
            return "❗ Formato incorrecto. Usa: Gasto 200 comida"

        try:
            monto = float(partes[1])
            descripcion = partes[2]

            usuario, _ = Usuario.objects.get_or_create(telefono=numero)

            Gasto.objects.create(
                usuario=usuario,
                monto=monto,
                descripcion=descripcion,
                fecha=timezone.now()
            )

            return f"💸 Gasto de {monto} registrado en '{descripcion}'."
        except ValueError:
            return "❗ El monto debe ser un número. Ej: Gasto 100 supermercado"

    elif "ver gastos" in texto:
        usuario = Usuario.objects.filter(telefono=numero).first()
        if not usuario:
            return "❗ No tienes gastos registrados aún."

        gastos = Gasto.objects.filter(usuario=usuario).order_by('-fecha')[:5]
        if not gastos:
            return "📭 No tienes gastos registrados aún."

        respuesta = "📊 Tus últimos gastos:\n"
        for gasto in gastos:
            respuesta += f"- {gasto.descripcion}: {gasto.monto} ({gasto.fecha.strftime('%d/%m')})\n"
        return respuesta

    return "🤖 Hola! Usa:\n• Gasto 100 comida\n• Ver gastos"


def enviar_mensaje(numero, mensaje):
    url = f"https://graph.facebook.com/v18.0/{settings.PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": numero,
        "text": {"body": mensaje}
    }
    response = requests.post(url, headers=headers, json=payload)
    print("Respuesta WhatsApp API:", response.json())
