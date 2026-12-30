# Latam Bot — Latam Net

**Versión 1.2.0 — Comunidad y estabilidad.** Bot independiente para la comunidad de Discord de Latam Net. Incluye estado de Minecraft Java/Bedrock, bienvenida, despedidas, seguimiento de invitaciones y boosts, autorol, verificación por rol, tickets con transcripción, moderación, encuestas, sugerencias y anuncios.

## Novedades de la versión 1.2.0
- `/version` muestra la versión y las mejoras actuales; `/botinfo` lee la misma versión desde `version.py`.
- Consultas de estado Java/Bedrock con límite de espera y caché breve para evitar pings repetidos; `/estado` y `/jugadores` tienen enfriamiento individual.
- Los errores comunes de permisos y comandos responden en privado; los fallos inesperados dejan un aviso resumido en el canal de registros.
- CI valida sintaxis, carga del registro slash y serialización de comandos, incluidos los grupos de 20 comandos de Minecraft y 20 de Comunidad.

## Funciones
- Minecraft y tienda: `/ip`, `/estado`, `/jugadores` para Java y Bedrock; `/shop` y `!shop` publican un embed con enlace a [Latam Shop](https://latam-shop.vercel.app). `/invite` deja seleccionar duración (1h, 6h, 12h, 1d, 7d o sin vencimiento) y usos (1, 5, 10, 25, 50, 100 o ilimitados); `!invite 1d 5` crea una invitación de un día y cinco usos. En `!invite`, usa `0` para ilimitados y `never` para que no venza. `/invite` permite seleccionar duración y usos; `!invite 1d 5` crea un enlace de 1 día con 5 usos. Duraciones: `1h`, `6h`, `12h`, `1d`, `7d`, `never`; usos: `1`, `5`, `10`, `25`, `50`, `100` o `0` para ilimitados. Estado, versión, latencia y lista de jugadores cuando el servidor la publica.
- Comunidad: `/ayuda`, `/reglas`, `/ticket`, `/verificar`, perfiles y estadísticas, bienvenida/despedida por canales separados, tracking de código de invitación y usos al entrar, avisos de boost/finalización y canal de invitaciones.
- Tickets privados con Soporte, Tienda, Reporte y Otro; límite de dos por usuario; botón de staff para tomar el caso, cerrar y guardar transcripción.
- Moderación: `/warn`, `/advertencias`, `/clear` y `/limpiar` (hasta 5,000 mensajes), `/timeout`, `/expulsar`, `/banear`, con verificaciones de jerarquía y bitácora.
- Comunidad profesional: `/perfil`, `/serverinfo`, `/invitaciones`, encuestas Sí/No con votos persistentes, sugerencias con reacciones de apoyo y anuncios oficiales.
- Moderación adicional: `/bloquear`, `/desbloquear`, `/slowmode`, `/tickets_abiertos`; SQLite conserva configuración, tickets, advertencias y votos.
- 20 comandos nuevos: `/avatar`, `/userinfo`, `/roleinfo`, `/channelinfo`, `/botinfo`, `/ping`, `/dado`, `/moneda`, `/elegir`, `/8ball`, `/calcular` (aritmética segura), `/mayusculas`, `/minusculas`, `/invertir`, `/contar`, `/abrazo`, `/ship` (entretenimiento), `/top_invites`, `/boosters` y `/emojis`.
- 20 comandos extra de utilidad: `/avatar`, `/userinfo`, `/roleinfo`, `/channelinfo`, `/botinfo`, `/ping`, `/dado`, `/moneda`, `/elegir`, `/8ball`, `/calcular` (aritmética segura), `/mayusculas`, `/minusculas`, `/invertir`, `/contar`, `/abrazo`, `/ship` (entretenimiento), `/top_invites`, `/boosters` y `/emojis`.
- 40 comandos nuevos agrupados: `/minecraft` incluye 20 guías de coordenadas, recetas, minería, Nether/End, encantamientos, pociones, mobs, redstone, faros, granjas y exploración. `/comunidad` incluye 20 herramientas de FAQ, presentaciones, sugerencias, eventos de Discord, encuestas, sorteos, tienda y actividades comunitarias. Usa `/minecraft` o `/comunidad` y selecciona el subcomando que aparece en Discord.

## Preparación e instalación
1. En Discord Developer Portal crea una aplicación y un bot; copia el token como secreto. En la pestaña **Bot** activa **Server Members Intent** para bienvenidas, despedidas, autorol y boosts, y **Message Content Intent** para que funcione `!shop`.
2. Invita el bot con scopes `bot` y `applications.commands`. Dale los permisos que usarás: ver canales, enviar mensajes, insertar enlaces, crear invitaciones, leer historial, gestionar canales (tickets), gestionar mensajes (limpiar/encuestas), moderar miembros, expulsar/banear y gestionar roles (verificación/autorol). Para tracking de invitaciones, el bot también requiere **Manage Server / Administrar servidor**; el intent de invitaciones ya está habilitado en el código. Mantén el rol del bot por encima de los roles que deba asignar o moderar.
3. En el archivo `.env` de la raíz escribe solo `DISCORD_TOKEN=tu_token_real`. `.env` ya está ignorado por Git; no lo subas ni pegues aquí. `.env.example` es una plantilla vacía.
4. Con Python 3.10 o posterior instala e inicia desde la raíz del repositorio:

```sh
pip install -r requirements.txt
python bot.py
```

5. Configura los avisos con `/configurar_bienvenida`, `/configurar_despedidas`, `/configurar_invitaciones` y `/configurar_boosts`, eligiendo un canal diferente para cada uno. `/configurar_despedidas` menciona al miembro que salió. Los registros de entrada muestran quién invitó, el código usado, los usos del enlace y cuántas entradas identificó el bot para ese invitador. `/invitaciones` consulta el conteo registrado. Para tickets, usa `/configurar_tickets` y luego `/panel_tickets`.

Al entrar alguien al servidor del equipo de staff (ID `1584298986142179350`), el bot envía un DM al usuario `1326657614464946280` con su rango más alto en Latam Net El Principal (ID `1556031497495122050`) y una detección de staff basada en permisos administrativos/moderación. El bot debe estar en ambos servidores, con Server Members Intent activado; el usuario destino debe permitir DMs del bot. El rol mostrado es el más alto en la jerarquía de Discord.

El conteo por invitador se acumula desde que Latam Bot empieza a observar entradas; no puede reconstruir con certeza miembros invitados antes de su instalación. Si Discord no deja leer invitaciones (permisos, invitación personalizada o OAuth), el mensaje avisa que no pudo identificar el enlace, sin inventarlo. Los boosts usan el evento premium de Discord.

## Railway
Sube el contenido de esta carpeta a un repositorio GitHub privado o propio. Crea un servicio desde ese repositorio, agrega `DISCORD_TOKEN` en Variables y usa `python bot.py` como Start Command. Para conservar configuración, advertencias, tickets y votos después de reinicios, agrega un volumen montado en `/data` y define la variable `DB_PATH=/data/latam_bot.db` en Railway. Railway recibe el token como variable secreta `DISCORD_TOKEN`; no subas `.env` a GitHub.

## Seguridad y alcance
No pongas tokens en el código, no compartas `.env`. El bot no genera cuentas falsas ni spam. Los comandos de moderación requieren permisos de Discord; respeta la jerarquía de roles. El ping de Minecraft puede no funcionar si el host deshabilitó consultas externas, aunque el servidor acepte conexiones.
