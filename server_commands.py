"""Forty grouped Minecraft and Latam Net Discord slash commands."""
import random
from datetime import datetime, timezone
import discord
from discord import app_commands

BRAND = 0x30265A
SHOP_URL = 'https://latam-shop.vercel.app'
minecraft = app_commands.Group(name='minecraft', description='Guías, trucos y herramientas para Minecraft en Latam Net')
comunidad = app_commands.Group(name='comunidad', description='Herramientas útiles para la comunidad de Latam Net')


def reply(title, body, color=BRAND):
    return discord.Embed(title=title, description=body[:4000], color=color)

# 20 Minecraft group commands
@minecraft.command(name='coordenadas', description='Convierte coordenadas entre el Overworld y el Nether')
async def mc_coordenadas(i: discord.Interaction, x: int, z: int, dimension: str):
    dim=dimension.strip().lower()
    if dim in ('overworld','mundo','superficie'):
        body=f'Para ir del Overworld al Nether: **X {x} → {int(x/8)}, Z {z} → {int(z/8)}**.'
    elif dim in ('nether','inframundo'):
        body=f'Para ubicar el portal correspondiente en el Overworld: **X {x} → {x*8}, Z {z} → {z*8}**.'
    else:
        return await i.response.send_message('Indica `overworld` o `nether`.',ephemeral=True)
    body += '\nLa coordenada Y no se convierte; revisa seguridad y portales cercanos antes de enlazarlos.'
    await i.response.send_message(embed=reply('🧭 Conversor de coordenadas',body))

@minecraft.command(name='crafteo', description='Consulta recetas básicas de fabricación')
@app_commands.choices(objeto=[
    app_commands.Choice(name='Mesa de crafteo',value='mesa'), app_commands.Choice(name='Horno',value='horno'),
    app_commands.Choice(name='Cofre',value='cofre'), app_commands.Choice(name='Antorchas',value='antorchas'),
    app_commands.Choice(name='Escudo',value='escudo'), app_commands.Choice(name='Mesa de encantamientos',value='encantamientos'),
    app_commands.Choice(name='Yunque',value='yunque'), app_commands.Choice(name='Cama',value='cama')])
async def mc_crafteo(i: discord.Interaction, objeto: app_commands.Choice[str]):
    recipes={
      'mesa':'4 tablones de cualquier madera, en una cuadrícula 2×2.',
      'horno':'8 bloques de piedra/cobblestone alrededor del espacio central.',
      'cofre':'8 tablones alrededor del espacio central.',
      'antorchas':'1 carbón o carbón vegetal sobre 1 palo; produce 4 antorchas.',
      'escudo':'6 tablones y 1 lingote de hierro en la mesa de crafteo.',
      'encantamientos':'4 obsidianas, 2 diamantes y 1 libro.',
      'yunque':'3 bloques de hierro y 4 lingotes de hierro.',
      'cama':'3 bloques de lana del mismo color y 3 tablones.'}
    await i.response.send_message(embed=reply(f'🧰 Receta: {objeto.name}',recipes[objeto.value]))

@minecraft.command(name='diamantes', description='Guía rápida para buscar diamantes')
async def mc_diamantes(i: discord.Interaction):
    await i.response.send_message(embed=reply('💎 Minería de diamantes','En versiones **1.18+**, suelen generarse más profundo; prueba alrededor de **Y=-58/-59** y confirma tu versión. Lleva pico de hierro o mejor, agua, antorchas, comida y bloques. Cuidado con lava; minería en ramas reduce exposición. La distribución cambia según versión y mundo.'))

@minecraft.command(name='hierro', description='Consejos para conseguir hierro')
async def mc_hierro(i: discord.Interaction):
    await i.response.send_message(embed=reply('⛏️ Hierro','El hierro aparece bajo tierra y también en zonas montañosas. Explora cuevas iluminándolas, usa pico de piedra o superior y funde el mineral en un horno. Lleva escudo, comida y bloques; la generación exacta cambia según versión y altura.'))

@minecraft.command(name='nether', description='Checklist para prepararte antes de entrar al Nether')
async def mc_nether(i: discord.Interaction):
    await i.response.send_message(embed=reply('🔥 Preparación para el Nether','• Lleva armadura, escudo, comida y bloques resistentes al fuego.\n• Usa al menos una pieza de armadura de oro para reducir ataques de piglins zombificados normales.\n• Anota las coordenadas del portal y lleva pedernal y acero.\n• Evita dormir en camas: explotan en el Nether.\n• Camina con cuidado cerca de lava y precipicios.'))

@minecraft.command(name='end', description='Lista lo necesario para preparar una expedición al End')
async def mc_end(i: discord.Interaction):
    await i.response.send_message(embed=reply('🌌 Expedición al End','Lleva armadura y armas, arco con flechas, comida, bloques, agua y pociones si ya las preparaste. Guarda las coordenadas del portal y acuerda con tu equipo cómo volver. Destruye cristales con cuidado y no mires directamente a los Enderman.'))

@minecraft.command(name='aldeanos', description='Guía básica de profesiones de aldeanos')
async def mc_aldeanos(i: discord.Interaction):
    await i.response.send_message(embed=reply('🧑‍🌾 Aldeanos','Las profesiones dependen de bloques de trabajo (por ejemplo, atril para bibliotecario, compostador para granjero y mesa de flechas para flechero). Un aldeano con intercambios ya realizados conserva su profesión. Las ofertas y precios pueden variar por versión, curaciones y reglas del mundo.'))

@minecraft.command(name='encantamientos', description='Recomienda encantamientos generales para tu equipo')
@app_commands.choices(equipo=[app_commands.Choice(name=x,value=x.lower()) for x in ['Pico','Espada','Armadura','Arco','Tridente']])
async def mc_encantamientos(i: discord.Interaction, equipo: app_commands.Choice[str]):
    data={
      'pico':'Eficiencia, Irrompibilidad y Reparación; Fortuna o Toque de seda según lo que quieras obtener.',
      'espada':'Filo o Castigo según tus enemigos, además de Saqueo, Irrompibilidad y Reparación.',
      'armadura':'Protección, Irrompibilidad y Reparación; botas con Caída de pluma ayudan contra caídas.',
      'arco':'Poder, Empuje, Llama e Irrompibilidad; Infinidad y Reparación no se combinan normalmente.',
      'tridente':'Lealtad o Canalización para lanzarlo; Propulsión acuática funciona con agua/lluvia. Algunas combinaciones son incompatibles.'}
    await i.response.send_message(embed=reply(f'✨ Encantamientos: {equipo.name}',data[equipo.value]))

@minecraft.command(name='pociones', description='Consulta ingredientes base para pociones comunes')
@app_commands.choices(tipo=[app_commands.Choice(name=x,value=x.lower()) for x in ['Curación','Rapidez','Resistencia al fuego','Visión nocturna','Fuerza']])
async def mc_pociones(i: discord.Interaction, tipo: app_commands.Choice[str]):
    data={'curación':'Poción rara + rodaja de sandía reluciente. Pólvora la convierte en arrojadiza.',
      'rapidez':'Poción rara + azúcar. Redstone puede prolongar duración; polvo luminoso aumenta potencia cuando la receta lo permite.',
      'resistencia al fuego':'Poción rara + crema de magma. Redstone puede prolongar duración.',
      'visión nocturna':'Poción rara + zanahoria dorada. Redstone puede prolongar duración.',
      'fuerza':'Poción rara + polvo de blaze. Revisa compatibilidad de modificadores en tu versión.'}
    await i.response.send_message(embed=reply(f'🧪 Poción de {tipo.name}',data[tipo.value]))

@minecraft.command(name='comida', description='Guía rápida de comida y saturación')
async def mc_comida(i: discord.Interaction):
    await i.response.send_message(embed=reply('🍖 Comida para aventurarte','Lleva alimentos fáciles de apilar y conseguir: pan, papas horneadas, zanahorias doradas o carne cocinada. La saturación importa además de la barra visible; los valores dependen del alimento. No entres a cuevas o al Nether con la barra baja.'))

@minecraft.command(name='biomas', description='Muestra biomas donde buscar recursos y estructuras')
async def mc_biomas(i: discord.Interaction):
    await i.response.send_message(embed=reply('🌍 Guía de biomas','• **Badlands/meseta:** terracota y oro en ciertas versiones.\n• **Jungla:** bambú, cacao y templos.\n• **Océano:** ruinas, naufragios y monumentos.\n• **Taiga:** aldeas y zorros.\n• **Montañas:** vistas y minerales expuestos.\nLa generación y las estructuras dependen de la edición, versión y semilla.'))

@minecraft.command(name='mobs', description='Consejos de combate contra criaturas hostiles')
@app_commands.choices(mob=[app_commands.Choice(name=x,value=x.lower()) for x in ['Creeper','Enderman','Esqueleto','Blaze','Warden']])
async def mc_mobs(i: discord.Interaction, mob: app_commands.Choice[str]):
    tips={'creeper':'Mantén distancia, usa escudo y retrocede después de golpear; no lo dejes acercarse a construcciones.',
      'enderman':'No lo mires a los ojos; agua y espacios bajos pueden ayudarte a controlar el combate.',
      'esqueleto':'Usa escudo para bloquear flechas y acércate con cobertura.',
      'blaze':'Lleva protección contra fuego o poción de resistencia al fuego; usa cobertura entre ataques.',
      'warden':'Es una amenaza de alto nivel: evita hacer ruido y escapa en vez de enfrentarlo si no estás preparado.'}
    await i.response.send_message(embed=reply(f'👾 Consejo: {mob.name}',tips[mob.value]))

@minecraft.command(name='armaduras', description='Compara los materiales para fabricar armadura')
async def mc_armaduras(i: discord.Interaction):
    await i.response.send_message(embed=reply('🛡️ Materiales de armadura','De menor a mayor protección habitual: cuero, oro, hierro, diamante y netherita. La cota de malla se consigue principalmente por botín/intercambio. El oro facilita tratar con piglins normales, pero se desgasta más rápido que hierro. La netherita requiere mejorar una pieza de diamante con plantilla y lingote.'))

@minecraft.command(name='redstone', description='Guía inicial de componentes de redstone')
async def mc_redstone(i: discord.Interaction):
    await i.response.send_message(embed=reply('🔴 Redstone para empezar','• Polvo: transmite señal.\n• Antorcha: fuente/inversor básico.\n• Repetidor: retrasa y extiende señal.\n• Comparador: compara o mide contenedores.\n• Observador: detecta cambios de bloque.\nPrueba mecanismos primero en una zona segura; algunos comportamientos varían entre Java y Bedrock.'))

@minecraft.command(name='faros', description='Explica materiales y alcance básico de un faro')
async def mc_faros(i: discord.Interaction):
    await i.response.send_message(embed=reply('🔆 Faro','El bloque de faro se fabrica con 5 cristales, 3 obsidianas y 1 estrella del Nether. Para activarlo necesita una pirámide válida de bloques de hierro, oro, esmeralda, diamante o netherita, con vista al cielo. Puedes mezclar materiales en la pirámide.'))

@minecraft.command(name='escudo', description='Consejos para fabricar y usar un escudo')
async def mc_escudo(i: discord.Interaction):
    await i.response.send_message(embed=reply('🛡️ Escudo','Receta habitual: 6 tablones y 1 lingote de hierro en una mesa de crafteo. Equípalo en la mano secundaria y úsalo para bloquear ataques frontales. Las explosiones, ataques especiales y ciertos efectos pueden atravesar o superar la defensa.'))




@minecraft.command(name='mineria', description='Checklist para salir a minar')
async def mc_mineria(i: discord.Interaction):
    await i.response.send_message(embed=reply('⛏️ Checklist de minería','Lleva pico de repuesto, antorchas, comida, escudo, agua, bloques baratos y espacio libre. Anota coordenadas del acceso. No caves directamente hacia abajo y marca el camino de regreso. En versiones modernas, considera llevar hierro para herramientas y cubeta para lava.'))

@minecraft.command(name='granjas', description='Ideas para granjas sencillas de supervivencia')
async def mc_granjas(i: discord.Interaction):
    await i.response.send_message(embed=reply('🌾 Granjas de supervivencia','Empieza con trigo, papas o zanahorias cerca de agua; usa luz para mantener el cultivo y protege el perímetro. Una granja de caña de azúcar ayuda con papel. Las granjas automáticas dependen mucho de edición, versión, distancia de simulación y reglas del servidor.'))

@minecraft.command(name='viaje', description='Prepara una lista antes de explorar lejos')
async def mc_viaje(i: discord.Interaction):
    await i.response.send_message(embed=reply('🧭 Antes de explorar','Lleva cama (no para usar en el Nether/End), comida, escudo, herramientas, barco si hay agua, mapa/brújula, bloques y una forma de guardar coordenadas. No lleves todo tu equipo valioso en el primer viaje.'))

@minecraft.command(name='encuentra', description='Sugiere cómo localizar una estructura sin inventar su posición')
@app_commands.choices(estructura=[app_commands.Choice(name=x,value=x.lower()) for x in ['Aldea','Fortaleza del Nether','Ciudad antigua','Mansión del bosque','Monumento oceánico']])
async def mc_encuentra(i: discord.Interaction, estructura: app_commands.Choice[str]):
    data={'aldea':'Explora llanuras, sabanas, desiertos, taigas o llanuras nevadas; la generación depende de la semilla.',
      'fortaleza del nether':'Recorre el Nether con cuidado; activa subtítulos si te ayudan a detectar blazes y marca el portal.',
      'ciudad antigua':'Busca biomas de montañas profundas y zonas de pizarra profunda; avanza en silencio.',
      'mansión del bosque':'Un cartógrafo puede ofrecer un mapa de explorador del bosque mediante intercambios, según versión.',
      'monumento oceánico':'Explora océanos profundos; los cartógrafos pueden ofrecer mapas oceánicos en algunas versiones.'}
    await i.response.send_message(embed=reply(f'🗺️ Cómo buscar: {estructura.name}',data[estructura.value]))

# 20 Discord community group commands
@comunidad.command(name='presentacion', description='Crea una plantilla para presentarte en Latam Net')
async def cm_presentacion(i: discord.Interaction):
    txt=f'¡Hola! Soy {i.user.mention}.\n🎮 Edición: \n🧱 Modo favorito: \n✨ Algo que me gusta construir: '
    await i.response.send_message(embed=reply('👋 Plantilla de presentación',txt),ephemeral=True)

@comunidad.command(name='enlaces', description='Muestra el enlace oficial de Latam Shop')
async def cm_enlaces(i: discord.Interaction):
    e=reply('🔗 Enlaces oficiales',f'🛒 [Latam Shop]({SHOP_URL})\n\nPide al staff que agregue otros enlaces oficiales si hace falta.')
    await i.response.send_message(embed=e)

@comunidad.command(name='faq', description='Responde preguntas frecuentes para nuevos miembros')
@app_commands.choices(tema=[app_commands.Choice(name=x,value=x) for x in ['Conectarme','Discord','Tienda','Soporte','Seguridad']])
async def cm_faq(i: discord.Interaction, tema: app_commands.Choice[str]):
    data={'Conectarme':'Usa `/ip` para consultar las direcciones configuradas. Comprueba que la edición y versión coincidan.',
      'Discord':'Lee `/reglas`, usa `/verificar` si está configurado y pide ayuda con `/ticket`.',
      'Tienda':f'Visita [Latam Shop]({SHOP_URL}). Para dudas sobre una compra, abre `/ticket`.',
      'Soporte':'Abre `/ticket` y elige Soporte. No compartas contraseñas, tokens ni códigos de inicio de sesión.',
      'Seguridad':'El staff nunca necesita tu contraseña ni token. Reporta enlaces sospechosos mediante un ticket.'}
    await i.response.send_message(embed=reply(f'❓ Pregunta frecuente: {tema.name}',data[tema.value]),ephemeral=True)

@comunidad.command(name='estado', description='Muestra cuántos miembros y boosts tiene el Discord')
async def cm_estado(i: discord.Interaction):
    g=i.guild
    e=reply(f'📊 Estado de {g.name}',f'Miembros: **{g.member_count or 0}**\nBoosts: **{g.premium_subscription_count or 0}**\nCanales: **{len(g.channels)}**\nRoles: **{len(g.roles)}**')
    await i.response.send_message(embed=e)


@comunidad.command(name='sugerir', description='Envía una sugerencia al canal configurado')
@app_commands.describe(idea='Tu propuesta para mejorar la comunidad')
async def cm_sugerir(i: discord.Interaction, idea: str):
    from bot import get_config, footer
    cfg=await get_config(i.guild.id)
    channel=i.guild.get_channel(cfg[9]) if cfg[9] else i.channel
    e=discord.Embed(title='💡 Sugerencia de la comunidad',description=idea[:3500],color=BRAND,timestamp=discord.utils.utcnow())
    e.set_author(name=i.user.display_name,icon_url=i.user.display_avatar.url)
    footer(e,cfg[0])
    msg=await channel.send(embed=e)
    for emoji in ('👍','👎'):
        try: await msg.add_reaction(emoji)
        except discord.HTTPException: pass
    await i.response.send_message(f'✅ Sugerencia publicada en {channel.mention}.',ephemeral=True)

@comunidad.command(name='encuesta', description='Publica una encuesta Sí/No en este canal')
@app_commands.describe(pregunta='Pregunta para la comunidad')
async def cm_encuesta(i: discord.Interaction, pregunta: str):
    e=reply('📊 Encuesta de la comunidad',pregunta)
    e.set_footer(text=f'Encuesta de {i.user.display_name} · vota con reacciones')
    msg=await i.channel.send(embed=e)
    for emoji in ('👍','👎'):
        try: await msg.add_reaction(emoji)
        except discord.HTTPException: pass
    await i.response.send_message(f'Encuesta publicada: {msg.jump_url}',ephemeral=True)

@comunidad.command(name='reporte', description='Abre un flujo de reporte y recuerda hacerlo por ticket privado')
async def cm_reporte(i: discord.Interaction):
    await i.response.send_message('Para que tu reporte quede privado, abre `/ticket` y elige **Reportar jugador**. Incluye fecha, canal/servidor y evidencia pertinente; no publiques datos privados.',ephemeral=True)

@comunidad.command(name='soporte', description='Abre el centro de soporte de Latam Net')
async def cm_soporte(i: discord.Interaction):
    await i.response.send_message('Abre `/ticket` y selecciona Soporte, Tienda, Reporte u Otro. El canal será privado para ti y el staff.',ephemeral=True)

@comunidad.command(name='comandos', description='Muestra comandos útiles organizados por categoría')
async def cm_comandos(i: discord.Interaction):
    await i.response.send_message(embed=reply('📚 Comandos útiles','**Minecraft:** `/ip`, `/estado`, `/jugadores`, `/minecraft`\n**Comunidad:** `/reglas`, `/ticket`, `/comunidad`\n**Tienda e invitaciones:** `/shop`, `/invite`\n**Moderación:** `/clear`, `/warn`, `/timeout` (solo staff).'))

@comunidad.command(name='pregunta', description='Publica una pregunta para conversar con la comunidad')
@app_commands.describe(texto='Pregunta apta para el canal')
async def cm_pregunta(i: discord.Interaction, texto: str):
    e=discord.Embed(title='💬 Pregunta para la comunidad',description=texto[:3500],color=BRAND)
    e.set_author(name=i.user.display_name,icon_url=i.user.display_avatar.url)
    msg=await i.channel.send(embed=e)
    try: await msg.add_reaction('💬')
    except discord.HTTPException: pass
    await i.response.send_message('Pregunta publicada.',ephemeral=True)

@comunidad.command(name='agradecer', description='Da las gracias a un miembro por ayudar a la comunidad')
async def cm_agradecer(i: discord.Interaction, miembro: discord.Member, motivo: str):
    if miembro.bot: return await i.response.send_message('Elige a una persona de la comunidad.',ephemeral=True)
    await i.response.send_message(embed=reply('💜 Reconocimiento',f'{i.user.mention} agradece a {miembro.mention}: {motivo[:800]}'))



@comunidad.command(name='boosts', description='Muestra nivel y número actual de boosts')
async def cm_boosts(i: discord.Interaction):
    g=i.guild
    await i.response.send_message(embed=reply('🚀 Boosts',f'Boosts actuales: **{g.premium_subscription_count or 0}**\nNivel de boost: **{g.premium_tier}**'))

@comunidad.command(name='sorteo', description='Elige al azar un ganador entre nombres separados por coma')
@app_commands.describe(nombres='Lista de participantes, separados por comas')
async def cm_sorteo(i: discord.Interaction,nombres:str):
    entries=[x.strip() for x in nombres.split(',') if x.strip()]
    if len(entries)<2 or len(entries)>200: return await i.response.send_message('Escribe de 2 a 200 participantes separados por coma.',ephemeral=True)
    await i.response.send_message(embed=reply('🎉 Ganador del sorteo',f'¡Felicidades a **{random.choice(entries)}**!\nParticipantes: {len(entries)}.'))

@comunidad.command(name='crear_evento', description='Crea un evento externo programado en Discord')
@app_commands.default_permissions(manage_events=True)
@app_commands.describe(titulo='Título',inicio_utc='Fecha/hora ISO en UTC, por ejemplo 2027-01-01T20:00',ubicacion='Lugar o dirección',descripcion='Detalles del evento')
async def cm_crear_evento(i: discord.Interaction,titulo:str,inicio_utc:str,ubicacion:str,descripcion:str=''):
    try:
        start=datetime.fromisoformat(inicio_utc.replace('Z','+00:00'))
        if start.tzinfo is None: start=start.replace(tzinfo=timezone.utc)
        start=start.astimezone(timezone.utc)
    except ValueError:
        return await i.response.send_message('Fecha inválida. Usa formato ISO UTC, por ejemplo `2027-01-01T20:00`.',ephemeral=True)
    if start <= datetime.now(timezone.utc): return await i.response.send_message('La hora debe ser futura.',ephemeral=True)
    try:
        event=await i.guild.create_scheduled_event(name=titulo[:100],start_time=start,entity_type=discord.EntityType.external,privacy_level=discord.PrivacyLevel.guild_only,location=ubicacion[:100],description=descripcion[:1000] or None,reason=f'Evento creado por {i.user}')
    except discord.Forbidden:
        return await i.response.send_message('Necesito permiso para gestionar eventos.',ephemeral=True)
    await i.response.send_message(f'✅ Evento programado: **{event.name}** — {discord.utils.format_dt(start,"F")}',ephemeral=True)

@comunidad.command(name='objetivo', description='Propón una meta comunitaria de Minecraft')
@app_commands.choices(tipo=[app_commands.Choice(name=x,value=x) for x in ['Construcción','Exploración','Cooperativo','Decoración']])
async def cm_objetivo(i: discord.Interaction,tipo:app_commands.Choice[str],idea:str):
    e=discord.Embed(title=f'🎯 Objetivo comunitario: {tipo.name}',description=idea[:3000],color=BRAND)
    e.set_author(name=i.user.display_name,icon_url=i.user.display_avatar.url)
    msg=await i.channel.send(embed=e)
    for emoji in ('⛏️','🎮'):
        try: await msg.add_reaction(emoji)
        except discord.HTTPException: pass
    await i.response.send_message('Objetivo publicado.',ephemeral=True)

@comunidad.command(name='normas', description='Muestra las reglas configuradas para el servidor')
async def cm_normas(i: discord.Interaction):
    from bot import get_config
    cfg=await get_config(i.guild.id)
    body=cfg[7] or 'Usa `/reglas` para consultar las reglas vigentes.'
    await i.response.send_message(embed=reply(f'📜 Normas de {cfg[0]}',body),ephemeral=True)


@comunidad.command(name='tienda', description='Abre Latam Shop en un embed')
async def cm_tienda(i: discord.Interaction):
    e=discord.Embed(title='🛒 Latam Shop',url=SHOP_URL,description=f'[Visita la tienda oficial]({SHOP_URL})',color=BRAND)
    await i.response.send_message(embed=e)

@comunidad.command(name='servidor', description='Muestra datos generales de Latam Net Discord')
async def cm_servidor(i: discord.Interaction):
    g=i.guild
    e=reply(f'🏰 {g.name}',f'Dueño: <@{g.owner_id}>\nMiembros: **{g.member_count or 0}**\nCreado: {discord.utils.format_dt(g.created_at,"D")}\nBoosts: **{g.premium_subscription_count or 0}**\nCanales: **{len(g.channels)}**')
    if g.icon: e.set_thumbnail(url=g.icon.url)
    await i.response.send_message(embed=e)

@comunidad.command(name='reaccion', description='Publica un mensaje comunitario con reacción')
@app_commands.choices(emoji=[app_commands.Choice(name=x,value=x) for x in ['⛏️','🎮','💜','🔥','🌟','🏆']])
async def cm_reaccion(i: discord.Interaction,emoji:app_commands.Choice[str],texto:str):
    msg=await i.channel.send(embed=reply('💬 Mensaje de la comunidad',texto[:3500]))
    try: await msg.add_reaction(emoji.value)
    except discord.HTTPException: pass
    await i.response.send_message('Publicado.',ephemeral=True)

@comunidad.command(name='desafio', description='Propone un reto amistoso de Minecraft para la comunidad')
@app_commands.choices(dificultad=[app_commands.Choice(name=x,value=x) for x in ['Fácil','Normal','Difícil']])
async def cm_desafio(i: discord.Interaction,dificultad:app_commands.Choice[str],reto:str):
    e=discord.Embed(title=f'🏆 Reto comunitario · {dificultad.name}',description=reto[:3000],color=BRAND)
    e.set_author(name=i.user.display_name,icon_url=i.user.display_avatar.url)
    msg=await i.channel.send(embed=e)
    for emoji in ('✅','⛏️'):
        try: await msg.add_reaction(emoji)
        except discord.HTTPException: pass
    await i.response.send_message('Reto publicado.',ephemeral=True)

SERVER_COMMAND_GROUPS=[minecraft,comunidad]
