"""Latam Bot: Discord community companion for Latam Net Minecraft."""
import os, re, time, io, asyncio
from datetime import timedelta
import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
from mcstatus import JavaServer, BedrockServer

load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN', '').strip()
DB_PATH = os.getenv('DB_PATH', 'latam_bot.db')
BRAND = 0x30265A
GREEN, RED, GOLD = 0x57F287, 0xED4245, 0xFEE75C
intents = discord.Intents.default()
intents.members = True
class LatamBot(commands.Bot):
    async def setup_hook(self):
        await db_init()
        self.add_view(TicketPanel())
        self.add_view(TicketControls())
        try:
            synced = await self.tree.sync()
            print(f'{len(synced)} comandos sincronizados.')
        except Exception as exc:
            print(f'Error sincronizando comandos: {exc!r}')

bot = LatamBot(command_prefix='!', intents=intents)

async def db_init():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript('''
        CREATE TABLE IF NOT EXISTS config(guild_id INTEGER PRIMARY KEY, guild_name TEXT DEFAULT 'Latam Net', java TEXT, bedrock TEXT, welcome_ch INTEGER, log_ch INTEGER, ticket_cat INTEGER, staff_role INTEGER, rules TEXT, verify_role INTEGER);
        CREATE TABLE IF NOT EXISTS tickets(channel_id INTEGER PRIMARY KEY, guild_id INTEGER, owner_id INTEGER, kind TEXT, claimed_by INTEGER, created REAL);
        CREATE TABLE IF NOT EXISTS warns(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, user_id INTEGER, moderator_id INTEGER, reason TEXT, created REAL);
        ''')
        await db.commit()

async def get_config(gid):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute('SELECT guild_name,java,bedrock,welcome_ch,log_ch,ticket_cat,staff_role,rules,verify_role FROM config WHERE guild_id=?', (gid,))
        row = await cur.fetchone()
    if row is None: return ('Latam Net', None, None, None, None, None, None, None, None)
    return row

async def set_config(gid, field, value):
    allowed = {'guild_name','java','bedrock','welcome_ch','log_ch','ticket_cat','staff_role','rules','verify_role'}
    if field not in allowed: raise ValueError('Campo de configuración no permitido')
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('INSERT OR IGNORE INTO config(guild_id) VALUES(?)', (gid,))
        await db.execute(f'UPDATE config SET {field}=? WHERE guild_id=?', (value,gid))
        await db.commit()

async def send_log(guild, title, description, color=BRAND):
    cfg = await get_config(guild.id)
    ch = guild.get_channel(cfg[4]) if cfg[4] else None
    if ch:
        try:
            e=discord.Embed(title=title, description=description[:4000], color=color, timestamp=discord.utils.utcnow())
            await ch.send(embed=e)
        except discord.HTTPException: pass

def footer(embed, name='Latam Net'):
    embed.set_footer(text=f'{name} • Latam Bot')
    return embed

async def staff_ok(interaction):
    cfg = await get_config(interaction.guild.id)
    role = interaction.guild.get_role(cfg[6]) if cfg[6] else None
    return interaction.user.guild_permissions.manage_channels or interaction.user.guild_permissions.administrator or (role and role in interaction.user.roles)

async def current_ticket(channel_id):
    async with aiosqlite.connect(DB_PATH) as db:
        cur=await db.execute('SELECT owner_id,kind,claimed_by FROM tickets WHERE channel_id=?',(channel_id,))
        return await cur.fetchone()

async def close_ticket(channel, closer):
    row=await current_ticket(channel.id)
    if not row: return
    lines=[]
    async for msg in channel.history(limit=500, oldest_first=True):
        text=msg.content or ''
        if msg.attachments: text += ' ' + ' '.join(a.url for a in msg.attachments)
        lines.append(f'[{msg.created_at:%Y-%m-%d %H:%M UTC}] {msg.author}: {text}')
    data='\n'.join(lines).encode('utf-8',errors='replace') or b'(sin mensajes)'
    cfg=await get_config(channel.guild.id)
    logch=channel.guild.get_channel(cfg[4]) if cfg[4] else None
    if logch:
        e=discord.Embed(title='Ticket cerrado', description=f'Canal: **{channel.name}**\nUsuario: <@{row[0]}>\nCerrado por: {closer.mention}\nTema: {row[1]}',color=RED)
        try: await logch.send(embed=e,file=discord.File(io.BytesIO(data),filename=f'{channel.name}-transcripcion.txt'))
        except discord.HTTPException: pass
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('DELETE FROM tickets WHERE channel_id=?',(channel.id,)); await db.commit()
    await channel.delete(reason=f'Ticket cerrado por {closer}')

class TicketControls(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)
    @discord.ui.button(label='Tomar ticket',emoji='🙋',style=discord.ButtonStyle.success,custom_id='latam:ticket:claim')
    async def claim(self, interaction, button):
        row=await current_ticket(interaction.channel_id)
        if not row: return await interaction.response.send_message('Este ticket ya no está activo.',ephemeral=True)
        if not await staff_ok(interaction): return await interaction.response.send_message('Solo el staff puede tomar tickets.',ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute('UPDATE tickets SET claimed_by=? WHERE channel_id=?',(interaction.user.id,interaction.channel_id)); await db.commit()
        await interaction.response.send_message(f'🙋 {interaction.user.mention} atenderá este ticket.')
    @discord.ui.button(label='Cerrar ticket',emoji='🔒',style=discord.ButtonStyle.danger,custom_id='latam:ticket:close')
    async def close(self, interaction, button):
        row=await current_ticket(interaction.channel_id)
        if not row: return await interaction.response.send_message('Este canal no es un ticket abierto.',ephemeral=True)
        if interaction.user.id != row[0] and not await staff_ok(interaction):
            return await interaction.response.send_message('Solo quien abrió el ticket o el staff puede cerrarlo.',ephemeral=True)
        await interaction.response.send_message('Cerrando y guardando la transcripción…',ephemeral=True)
        await close_ticket(interaction.channel,interaction.user)

class TicketSelect(discord.ui.Select):
    def __init__(self):
        super().__init__(placeholder='Elige el motivo del ticket…',custom_id='latam:ticket:select',options=[
            discord.SelectOption(label='Soporte',emoji='🛠️',description='Ayuda con Minecraft o Discord'),
            discord.SelectOption(label='Tienda',emoji='🛒',description='Compras, rangos y pagos'),
            discord.SelectOption(label='Reportar jugador',emoji='🚨',description='Reporta una situación al staff'),
            discord.SelectOption(label='Otro',emoji='💬',description='Cualquier otro asunto')])
    async def callback(self, interaction):
        async with aiosqlite.connect(DB_PATH) as db:
            cur=await db.execute('SELECT COUNT(*) FROM tickets WHERE guild_id=? AND owner_id=?',(interaction.guild.id,interaction.user.id)); count=(await cur.fetchone())[0]
        if count>=2: return await interaction.response.send_message('Ya tienes dos tickets abiertos. Cierra uno antes de abrir otro.',ephemeral=True)
        cfg=await get_config(interaction.guild.id)
        category=interaction.guild.get_channel(cfg[5]) if cfg[5] else interaction.channel.category
        overwrites={interaction.guild.default_role:discord.PermissionOverwrite(view_channel=False),interaction.user:discord.PermissionOverwrite(view_channel=True,send_messages=True,read_message_history=True,attach_files=True),interaction.guild.me:discord.PermissionOverwrite(view_channel=True,send_messages=True,manage_channels=True,read_message_history=True)}
        role=interaction.guild.get_role(cfg[6]) if cfg[6] else None
        if role: overwrites[role]=discord.PermissionOverwrite(view_channel=True,send_messages=True,read_message_history=True)
        safe=re.sub(r'[^a-z0-9-]','',interaction.user.name.lower().replace(' ','-'))[:35] or 'usuario'
        channel=await interaction.guild.create_text_channel(f'{self.values[0].lower().replace(" ","-")}-{safe}',category=category,overwrites=overwrites,reason='Ticket de soporte Latam Net')
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute('INSERT INTO tickets VALUES(?,?,?,?,?,?)',(channel.id,interaction.guild.id,interaction.user.id,self.values[0],None,time.time())); await db.commit()
        embed=discord.Embed(title=f'🎫 {self.values[0]}',description=f'Hola {interaction.user.mention}. Explica aquí tu caso; evita compartir contraseñas o tokens.',color=BRAND)
        await channel.send(content=role.mention if role else None,embed=footer(embed,cfg[0]),view=TicketControls())
        await interaction.response.send_message(f'Ticket abierto: {channel.mention}',ephemeral=True)

class TicketPanel(discord.ui.View):
    def __init__(self): super().__init__(timeout=None); self.add_item(TicketSelect())

@bot.event
async def on_ready(): print(f'Latam Bot conectado como {bot.user}')

@bot.event
async def on_member_join(member):
    cfg=await get_config(member.guild.id)
    channel=member.guild.get_channel(cfg[3]) if cfg[3] else None
    if channel:
        e=discord.Embed(title=f'¡Bienvenido/a a {cfg[0]}! ⛏️',description=f'Qué bueno tenerte, {member.mention}. Revisa las reglas y prepárate para jugar.',color=BRAND)
        e.set_thumbnail(url=member.display_avatar.url); footer(e,cfg[0]); await channel.send(embed=e)
    account_age=(discord.utils.utcnow()-member.created_at).days
    note=f'{member.mention} se unió. Cuenta creada hace {account_age} días.'
    await send_log(member.guild,'📥 Nuevo miembro',note,GREEN)

@bot.event
async def on_member_remove(member): await send_log(member.guild,'👋 Miembro salió',f'{member} (`{member.id}`) salió del servidor.',RED)
@bot.event
async def on_message_delete(message):
    if message.guild and not message.author.bot: await send_log(message.guild,'🗑️ Mensaje eliminado',f'Autor: {message.author.mention}\nCanal: {message.channel.mention}\nContenido: {(message.content or "(sin texto)")[:1800]}',GOLD)
@bot.event
async def on_message_edit(before,after):
    if after.guild and not after.author.bot and before.content!=after.content:
        await send_log(after.guild,'✏️ Mensaje editado',f'Autor: {after.author.mention}\nCanal: {after.channel.mention}\nAntes: {(before.content or "(sin texto)")[:800]}\nDespués: {(after.content or "(sin texto)")[:800]}',GOLD)

# Public commands
@bot.tree.command(name='ayuda',description='Muestra las funciones de Latam Bot')
async def ayuda(i:discord.Interaction):
    cfg=await get_config(i.guild.id)
    e=discord.Embed(title=f'Latam Bot • {cfg[0]}',description='**Minecraft**\n`/ip` · `/estado` · `/jugadores`\n\n**Comunidad**\n`/reglas` · `/ticket` · `/verificar`\n\n**Staff**\n`/configuracion` · `/mod` · `/tickets`',color=BRAND)
    await i.response.send_message(embed=footer(e,cfg[0]),ephemeral=True)

@bot.tree.command(name='ip',description='Muestra las direcciones configuradas de Minecraft')
async def ip(i:discord.Interaction):
    cfg=await get_config(i.guild.id); lines=[]
    if cfg[1]: lines.append(f'**Java:** `{cfg[1]}`')
    if cfg[2]: lines.append(f'**Bedrock:** `{cfg[2]}`')
    e=discord.Embed(title=f'Conéctate a {cfg[0]} ⛏️',description='\n'.join(lines) if lines else 'Las direcciones aún no están configuradas. Pídele al staff que use `/configurar_ip`.',color=BRAND)
    e.add_field(name='Consejo',value='Confirma que estás usando la edición y versión compatibles.',inline=False)
    await i.response.send_message(embed=footer(e,cfg[0]))

async def get_mc_status(address,edition):
    if edition=='Java':
        server=await JavaServer.async_lookup(address); status=await server.async_status()
    else:
        server=await BedrockServer.async_lookup(address); status=await server.async_status()
    return status

async def command_status(i,edition):
    cfg=await get_config(i.guild.id); address=cfg[1] if edition=='Java' else cfg[2]
    await i.response.defer(thinking=True)
    if not address: return await i.followup.send(f'La dirección de **{edition}** todavía no está configurada; el staff puede usar `/configurar_ip`.')
    try:
        status=await get_mc_status(address,edition)
        e=discord.Embed(title=f'{cfg[0]} • Minecraft {edition}',description='🟢 **En línea**',color=GREEN)
        e.add_field(name='Jugadores',value=f'{status.players.online}/{status.players.max}',inline=True)
        e.add_field(name='Versión',value=str(status.version.name)[:100],inline=True)
        e.add_field(name='Latencia',value=f'{round(status.latency)} ms',inline=True)
        if status.players.sample:
            e.add_field(name='Conectados',value=', '.join(p.name for p in status.players.sample[:15])[:1000],inline=False)
        await i.followup.send(embed=footer(e,cfg[0]))
    except Exception:
        e=discord.Embed(title=f'{cfg[0]} • Minecraft {edition}',description='🔴 No respondió. Puede estar apagado o la IP/puerto configurados son incorrectos.',color=RED)
        await i.followup.send(embed=footer(e,cfg[0]))

@bot.tree.command(name='estado',description='Revisa si Minecraft Java o Bedrock está en línea')
@app_commands.choices(edicion=[app_commands.Choice(name='Java',value='Java'),app_commands.Choice(name='Bedrock',value='Bedrock')])
async def estado(i:discord.Interaction,edicion:app_commands.Choice[str]): await command_status(i,edicion.value)

@bot.tree.command(name='jugadores',description='Muestra cuántos jugadores están conectados')
@app_commands.choices(edicion=[app_commands.Choice(name='Java',value='Java'),app_commands.Choice(name='Bedrock',value='Bedrock')])
async def jugadores(i:discord.Interaction,edicion:app_commands.Choice[str]): await command_status(i,edicion.value)

@bot.tree.command(name='reglas',description='Muestra las reglas del servidor')
async def reglas(i:discord.Interaction):
    cfg=await get_config(i.guild.id); text=cfg[7] or '• Respeta a los demás.\n• No uses trampas, exploits ni clientes no permitidos.\n• No hagas spam ni promociones sin permiso.\n• Sigue las indicaciones del staff.'
    e=discord.Embed(title=f'Reglas de {cfg[0]}',description=text[:4000],color=BRAND)
    await i.response.send_message(embed=footer(e,cfg[0]))

@bot.tree.command(name='ticket',description='Abre un ticket privado con el equipo de Latam Net')
async def ticket(i:discord.Interaction):
    await i.response.send_message('Elige el motivo para abrir tu ticket:',view=TicketPanel(),ephemeral=True)

@bot.tree.command(name='verificar',description='Obtén acceso al servidor de Discord')
async def verificar(i:discord.Interaction):
    cfg=await get_config(i.guild.id); rid=cfg[8]
    if not rid: return await i.response.send_message('La verificación no está configurada. Pídele al staff que use `/configurar_verificacion`.',ephemeral=True)
    role=i.guild.get_role(rid)
    if role is None: return await i.response.send_message('El rol configurado ya no existe; avisa al staff.',ephemeral=True)
    if role in i.user.roles: return await i.response.send_message('Ya tienes el rol de acceso. ¡Bienvenido!',ephemeral=True)
    try:
        await i.user.add_roles(role,reason='Verificación de Latam Bot')
        await i.response.send_message(f'✅ Listo, ya tienes {role.mention}.',ephemeral=True)
    except discord.Forbidden: await i.response.send_message('No tengo permisos para asignar ese rol. Avisa al staff.',ephemeral=True)

# Configuration commands (admin-only)
@bot.tree.command(name='configuracion',description='Muestra la configuración actual del bot')
@app_commands.default_permissions(administrator=True)
async def configuracion(i:discord.Interaction):
    cfg=await get_config(i.guild.id)
    def mention(cid): return f'<#{cid}>' if cid else 'Sin configurar'
    e=discord.Embed(title='Configuración de Latam Bot',color=BRAND)
    e.add_field(name='Nombre',value=cfg[0],inline=True); e.add_field(name='Java',value=cfg[1] or 'Sin configurar',inline=True); e.add_field(name='Bedrock',value=cfg[2] or 'Sin configurar',inline=True)
    e.add_field(name='Bienvenidas',value=mention(cfg[3]),inline=True); e.add_field(name='Registros',value=mention(cfg[4]),inline=True); e.add_field(name='Categoría tickets',value=mention(cfg[5]),inline=True)
    e.add_field(name='Rol staff',value=f'<@&{cfg[6]}>' if cfg[6] else 'Administradores',inline=True); e.add_field(name='Rol verificación',value=f'<@&{cfg[8]}>' if cfg[8] else 'Desactivada',inline=True)
    await i.response.send_message(embed=e,ephemeral=True)

@bot.tree.command(name='configurar_ip',description='Configura dirección Java y/o Bedrock (admin)')
@app_commands.default_permissions(administrator=True)
@app_commands.describe(java='Host y puerto opcional para Java; déjalo vacío para no cambiar',bedrock='Host y puerto opcional para Bedrock; déjalo vacío para no cambiar')
async def configurar_ip(i:discord.Interaction,java:str|None=None,bedrock:str|None=None):
    if not java and not bedrock: return await i.response.send_message('Indica al menos una dirección.',ephemeral=True)
    if java: await set_config(i.guild.id,'java',java.strip()[:255])
    if bedrock: await set_config(i.guild.id,'bedrock',bedrock.strip()[:255])
    await i.response.send_message('✅ Direcciones actualizadas. Usa `/ip` para revisarlas.',ephemeral=True)

@bot.tree.command(name='configurar_bienvenida',description='Define el canal de bienvenida (admin)')
@app_commands.default_permissions(administrator=True)
async def configurar_bienvenida(i:discord.Interaction,canal:discord.TextChannel):
    await set_config(i.guild.id,'welcome_ch',canal.id); await i.response.send_message(f'✅ Bienvenidas en {canal.mention}.',ephemeral=True)

@bot.tree.command(name='configurar_registros',description='Define el canal de registros y transcripciones (admin)')
@app_commands.default_permissions(administrator=True)
async def configurar_registros(i:discord.Interaction,canal:discord.TextChannel):
    await set_config(i.guild.id,'log_ch',canal.id); await i.response.send_message(f'✅ Registros y transcripciones en {canal.mention}.',ephemeral=True)

@bot.tree.command(name='configurar_tickets',description='Define la categoría de Discord donde se abrirán tickets (admin)')
@app_commands.default_permissions(administrator=True)
async def configurar_tickets(i:discord.Interaction,categoria:discord.CategoryChannel,rol_staff:discord.Role|None=None):
    await set_config(i.guild.id,'ticket_cat',categoria.id)
    if rol_staff: await set_config(i.guild.id,'staff_role',rol_staff.id)
    await i.response.send_message(f'✅ Tickets en **{categoria.name}**.'+(f' Staff: {rol_staff.mention}.' if rol_staff else ''),ephemeral=True)

@bot.tree.command(name='configurar_verificacion',description='Define el rol que se asigna con /verificar (admin)')
@app_commands.default_permissions(administrator=True)
async def configurar_verificacion(i:discord.Interaction,rol:discord.Role):
    if rol >= i.guild.me.top_role: return await i.response.send_message('Mueve mi rol por encima del rol de verificación para poder asignarlo.',ephemeral=True)
    await set_config(i.guild.id,'verify_role',rol.id); await i.response.send_message(f'✅ Rol de verificación: {rol.mention}.',ephemeral=True)

@bot.tree.command(name='configurar_reglas',description='Guarda el texto de reglas que mostrará /reglas (admin)')
@app_commands.default_permissions(administrator=True)
@app_commands.describe(texto='Reglas en un solo texto; máximo 4000 caracteres')
async def configurar_reglas(i:discord.Interaction,texto:str):
    await set_config(i.guild.id,'rules',texto[:4000]); await i.response.send_message('✅ Reglas actualizadas.',ephemeral=True)

@bot.tree.command(name='configurar_nombre',description='Cambia el nombre de comunidad que usa Latam Bot (admin)')
@app_commands.default_permissions(administrator=True)
async def configurar_nombre(i:discord.Interaction,nombre:str):
    await set_config(i.guild.id,'guild_name',nombre[:80]); await i.response.send_message(f'✅ Nombre establecido: **{nombre[:80]}**.',ephemeral=True)

@bot.tree.command(name='panel_tickets',description='Publica un panel de tickets en este canal (admin)')
@app_commands.default_permissions(administrator=True)
async def panel_tickets(i:discord.Interaction):
    cfg=await get_config(i.guild.id); e=discord.Embed(title=f'🎫 Centro de soporte • {cfg[0]}',description='Elige una opción para abrir un canal privado con el staff. No compartas contraseñas ni tokens.',color=BRAND)
    await i.channel.send(embed=footer(e,cfg[0]),view=TicketPanel()); await i.response.send_message('✅ Panel de tickets publicado.',ephemeral=True)

# Moderation commands
@bot.tree.command(name='warn',description='Advierte a un miembro y registra el motivo (staff)')
@app_commands.default_permissions(moderate_members=True)
async def warn(i:discord.Interaction,miembro:discord.Member,motivo:str):
    if miembro==i.user or miembro.bot: return await i.response.send_message('No puedes advertir a esa cuenta.',ephemeral=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('INSERT INTO warns(guild_id,user_id,moderator_id,reason,created) VALUES(?,?,?,?,?)',(i.guild.id,miembro.id,i.user.id,motivo[:1000],time.time())); await db.commit()
        cur=await db.execute('SELECT COUNT(*) FROM warns WHERE guild_id=? AND user_id=?',(i.guild.id,miembro.id)); count=(await cur.fetchone())[0]
    await send_log(i.guild,'⚠️ Advertencia',f'{miembro.mention} recibió advertencia #{count} de {i.user.mention}.\nMotivo: {motivo}',GOLD)
    await i.response.send_message(f'⚠️ Advertencia registrada para {miembro.mention}. Total: **{count}**.',ephemeral=True)

@bot.tree.command(name='advertencias',description='Consulta las advertencias de un miembro (staff)')
@app_commands.default_permissions(moderate_members=True)
async def advertencias(i:discord.Interaction,miembro:discord.Member):
    async with aiosqlite.connect(DB_PATH) as db:
        cur=await db.execute('SELECT moderator_id,reason,created FROM warns WHERE guild_id=? AND user_id=? ORDER BY id DESC LIMIT 10',(i.guild.id,miembro.id)); rows=await cur.fetchall()
    if not rows: return await i.response.send_message(f'{miembro.mention} no tiene advertencias.',ephemeral=True)
    desc='\n'.join(f'• <t:{int(ts)}:d> — <@{mod}>: {reason}' for mod,reason,ts in rows)
    await i.response.send_message(embed=discord.Embed(title=f'Advertencias de {miembro}',description=desc[:4000],color=GOLD),ephemeral=True)

@bot.tree.command(name='limpiar',description='Elimina mensajes recientes de este canal (staff)')
@app_commands.default_permissions(manage_messages=True)
@app_commands.describe(cantidad='Cantidad de mensajes, entre 1 y 100')
async def limpiar(i:discord.Interaction,cantidad:app_commands.Range[int,1,100]):
    await i.response.defer(ephemeral=True,thinking=True)
    deleted=await i.channel.purge(limit=cantidad)
    await i.followup.send(f'🧹 Eliminé {len(deleted)} mensajes.',ephemeral=True)
    await send_log(i.guild,'🧹 Mensajes eliminados',f'{i.user.mention} eliminó {len(deleted)} mensajes en {i.channel.mention}.',GOLD)

@bot.tree.command(name='timeout',description='Silencia temporalmente a un miembro (staff)')
@app_commands.default_permissions(moderate_members=True)
@app_commands.describe(minutos='Duración entre 1 y 40320 minutos')
async def timeout_cmd(i:discord.Interaction,miembro:discord.Member,minutos:app_commands.Range[int,1,40320],motivo:str='Sin motivo especificado'):
    if miembro.top_role>=i.user.top_role and i.user.id!=i.guild.owner_id: return await i.response.send_message('No puedes moderar a alguien con un rol igual o superior al tuyo.',ephemeral=True)
    try:
        await miembro.timeout(timedelta(minutes=minutos),reason=f'{i.user}: {motivo}')
        await i.response.send_message(f'⏳ {miembro.mention} quedó en timeout por {minutos} minutos.',ephemeral=True)
        await send_log(i.guild,'⏳ Timeout',f'{miembro.mention} por {minutos} min. Moderador: {i.user.mention}. Motivo: {motivo}',GOLD)
    except discord.Forbidden: await i.response.send_message('Me faltan permisos o el rol del miembro está por encima del mío.',ephemeral=True)

@bot.tree.command(name='expulsar',description='Expulsa a un miembro del servidor (staff)')
@app_commands.default_permissions(kick_members=True)
async def expulsar(i:discord.Interaction,miembro:discord.Member,motivo:str='Sin motivo especificado'):
    if miembro.top_role>=i.user.top_role and i.user.id!=i.guild.owner_id: return await i.response.send_message('No puedes expulsar a alguien con rol igual o superior al tuyo.',ephemeral=True)
    try:
        await miembro.kick(reason=f'{i.user}: {motivo}'); await i.response.send_message(f'👢 Expulsé a {miembro}.',ephemeral=True)
        await send_log(i.guild,'👢 Miembro expulsado',f'{miembro} por {i.user.mention}. Motivo: {motivo}',RED)
    except discord.Forbidden: await i.response.send_message('Me faltan permisos o el rol del miembro está por encima del mío.',ephemeral=True)

@bot.tree.command(name='banear',description='Banea a un miembro del servidor (staff)')
@app_commands.default_permissions(ban_members=True)
async def banear(i:discord.Interaction,miembro:discord.Member,motivo:str='Sin motivo especificado'):
    if miembro.top_role>=i.user.top_role and i.user.id!=i.guild.owner_id: return await i.response.send_message('No puedes banear a alguien con rol igual o superior al tuyo.',ephemeral=True)
    try:
        await miembro.ban(reason=f'{i.user}: {motivo}',delete_message_days=0); await i.response.send_message(f'🔨 Baneé a {miembro}.',ephemeral=True)
        await send_log(i.guild,'🔨 Miembro baneado',f'{miembro} por {i.user.mention}. Motivo: {motivo}',RED)
    except discord.Forbidden: await i.response.send_message('Me faltan permisos o el rol del miembro está por encima del mío.',ephemeral=True)

@bot.tree.command(name='latencia',description='Comprueba si Latam Bot responde')
async def latencia(i:discord.Interaction): await i.response.send_message(f'🏓 Latam Bot responde. Latencia: {round(bot.latency*1000)} ms.',ephemeral=True)

if not TOKEN: raise SystemExit('Falta DISCORD_TOKEN; configura las variables de entorno antes de iniciar el bot.')
bot.run(TOKEN)
