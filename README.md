# Latam Bot — Latam Net

Bot independiente para la comunidad de Discord de Latam Net. Incluye estado de Minecraft Java/Bedrock, bienvenida, autorol, verificación por rol, tickets con transcripción, moderación, registros, encuestas, sugerencias y anuncios.

## Funciones
- Minecraft: `/ip`, `/estado`, `/jugadores` para Java y Bedrock; estado, versión, latencia y lista de jugadores cuando el servidor la publica.
- Comunidad: `/ayuda`, `/reglas`, `/ticket`, `/verificar`, bienvenida al canal configurado y registros de mensajes editados/eliminados y altas/salidas.
- Tickets privados con Soporte, Tienda, Reporte y Otro; límite de dos por usuario; botón de staff para tomar el caso, cerrar y guardar transcripción.
- Moderación: `/warn`, `/advertencias`, `/limpiar`, `/timeout`, `/expulsar`, `/banear`, con verificaciones de jerarquía y bitácora.
- Comunidad profesional: `/perfil`, `/serverinfo`, encuestas Sí/No con votos persistentes, sugerencias con reacciones de apoyo y anuncios oficiales.
- Moderación adicional: `/bloquear`, `/desbloquear`, `/slowmode`, `/tickets_abiertos`; SQLite conserva configuración, tickets, advertencias y votos.

## Preparación e instalación
1. En Discord Developer Portal crea una aplicación y un bot; copia el token como secreto. En la pestaña Bot activa **Server Members Intent** para que funcionen bienvenidas y autorol.
2. Invita el bot con scopes `bot` y `applications.commands`. Permisos necesarios según funciones: ver canales, enviar mensajes, insertar enlaces, leer historial, gestionar canales (tickets), gestionar mensajes (limpiar/encuestas), moderar miembros, expulsar y banear, gestionar roles (verificación y autorol). Mantén el rol del bot por encima de los roles que deba asignar o moderar.
3. En `latam_bot/.env` escribe solo la variable `DISCORD_TOKEN=tu_token_real`. El archivo `.env` ya está ignorado por Git; no lo subas ni pegues aquí. `.env.example` es solo una plantilla sin token.
4. Python 3.10 o posterior:

```sh
pip install -r requirements.txt
python bot.py
```

5. En Discord, el administrador configura el bot con `/configurar_ip` y los demás comandos `/configurar_...`; ejecuta `/panel_tickets` en el canal donde quieras publicar el panel.

## Railway
Sube el contenido de esta carpeta a un repositorio GitHub privado o propio. Crea un servicio desde ese repositorio, agrega `DISCORD_TOKEN` en Variables y usa `python bot.py` como Start Command. Para conservar configuración, advertencias, tickets y votos después de reinicios, agrega un volumen montado en `/data` y define la variable `DB_PATH=/data/latam_bot.db` en Railway. Railway recibe el token como variable secreta `DISCORD_TOKEN`; no subas `.env` a GitHub.

## Seguridad y alcance
No pongas tokens en el código, no compartas `.env`. El bot no genera cuentas falsas ni spam. Los comandos de moderación requieren permisos de Discord; respeta la jerarquía de roles. El ping de Minecraft puede no funcionar si el host deshabilitó consultas externas, aunque el servidor acepte conexiones.
