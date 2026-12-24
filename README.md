# Latam Bot — Latam Net

Bot independiente para la comunidad de Discord de Latam Net. Incluye integración de estado de Minecraft Java/Bedrock, bienvenida, configuración por slash commands, verificación por rol, tickets privados y moderación.

## Funciones
- Minecraft: `/ip`, `/estado`, `/jugadores` para Java y Bedrock; estado, versión, latencia y lista de jugadores cuando el servidor la publica.
- Comunidad: `/ayuda`, `/reglas`, `/ticket`, `/verificar`, bienvenida al canal configurado y registros de mensajes editados/eliminados y altas/salidas.
- Tickets privados con Soporte, Tienda, Reporte y Otro; límite de dos por usuario; botón de staff para tomar el caso, cerrar y guardar transcripción.
- Moderación: `/warn`, `/advertencias`, `/limpiar`, `/timeout`, `/expulsar`, `/banear`, con verificaciones de jerarquía y bitácora.
- Configuración de servidor: `/configurar_nombre`, `/configurar_ip`, `/configurar_bienvenida`, `/configurar_registros`, `/configurar_tickets`, `/configurar_verificacion`, `/configurar_reglas`, `/configuracion`, `/panel_tickets`.
- Base SQLite persistente para configuración y advertencias. Bot independiente: no modifica otro bot ni borra canales/roles.

## Preparación e instalación
1. En Discord Developer Portal crea una aplicación y un bot; copia el token como secreto.
2. Invita el bot con scopes `bot` y `applications.commands`. Permisos recomendados: ver canales, enviar mensajes, insertar enlaces, leer historial, gestionar canales, gestionar mensajes, moderar miembros, expulsar/banear miembros y gestionar roles (solo para `/verificar`).
3. En `latam_bot`, copia `.env.example` como `.env` y agrega `DISCORD_TOKEN`.
4. Python 3.10 o posterior:

```sh
pip install -r requirements.txt
python bot.py
```

5. En Discord, el administrador configura el bot con `/configurar_ip` y los demás comandos `/configurar_...`; ejecuta `/panel_tickets` en el canal donde quieras publicar el panel.

## Railway
Sube el contenido de esta carpeta a un repositorio GitHub privado o propio. Crea un servicio desde ese repositorio, agrega `DISCORD_TOKEN` en Variables y usa `python bot.py` como Start Command. Para conservar configuración y advertencias después de reinicios, agrega un volumen montado en `/data` y define `DB_PATH=/data/latam_bot.db`. No guardes `.env` en GitHub.

## Seguridad y alcance
No pongas tokens en el código, no compartas `.env`. El bot no genera cuentas falsas ni spam. Los comandos de moderación requieren permisos de Discord; respeta la jerarquía de roles. El ping de Minecraft puede no funcionar si el host deshabilitó consultas externas, aunque el servidor acepte conexiones.
