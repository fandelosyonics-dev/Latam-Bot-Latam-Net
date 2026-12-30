"""Latam Bot: Discord community companion for Latam Net Minecraft."""
import os, re, time, io, asyncio
from datetime import timedelta
import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
from mcstatus import JavaServer, BedrockServer
from extra_commands import EXTRA_COMMANDS
from server_commands import SERVER_COMMAND_GROUPS
from version import BOT_VERSION

load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN', '').strip()
DB_PATH = os.getenv('DB_PATH', 'latam_bot.db')
# Cross-server staff entry alerts (IDs provided by the server owner).
STAFF_TEAM_GUILD_ID = int(os.getenv('STAFF_TEAM_GUILD_ID', '1584298986142179350'))
MAIN_GUILD_ID = int(os.getenv('MAIN_GUILD_ID', '1556031497495122050'))
STAFF_ALERT_USER_ID = int(os.getenv('STAFF_ALERT_USER_ID', '1326657614464946280'))
BRAND = 0x30265A
GREEN, RED, GOLD = 0x57F287, 0xED4245, 0xFEE75C
intents = discord.Intents.default()
intents.members = True
intents.invites = True
intents.message_content = True
class LatamBot(commands.Bot):
    async def setup_hook(self):
        await db_init()
        self.add_view(TicketPanel())
        self.add_view(TicketControls())
        self.add_view(PollView())
        self.add_view(SuggestionView())
        for extra_command in EXTRA_COMMANDS:
            self.tree.add_command(extra_command)
        for command_group in SERVER_COMMAND_GROUPS:
            self.tree.add_command(command_group)
        try:
            synced = await self.tree.sync()
            print(f'{len(synced)} comandos sincronizados.')
        except Exception as exc:
            print(f'Error sincronizando comandos: {exc!r}')

bot = LatamBot(command_prefix='!', intents=intents)
bot.invite_cache = {}
# Cache successful Minecraft status lookups to avoid unnecessary repeated pings.
MC_STATUS_CACHE_SECONDS = 20
MC_STATUS_TIMEOUT_SECONDS = 8
_mc_status_cache = {}
_mc_status_locks = {}

async def cached_mc_status(address, edition):
    key=(address.strip().lower(),edition)
    now=time.monotonic()
    cached=_mc_status_cache.get(key)
    if cached and now-cached[0] < MC_STATUS_CACHE_SECONDS:
        return cached[1], True
    lock=_mc_status_locks.setdefault(key,asyncio.Lock())
    async with lock:
        now=time.monotonic()
        cached=_mc_status_cache.get(key)
        if cached and now-cached[0] < MC_STATUS_CACHE_SECONDS:
            return cached[1], True
        status=await asyncio.wait_for(get_mc_status(address,edition),timeout=MC_STATUS_TIMEOUT_SECONDS)
        _mc_status_cache[key]=(time.monotonic(),status)
        if len(_mc_status_cache)>64:
            oldest=min(_mc_status_cache,key=lambda k:_mc_status_cache[k][0])
            _mc_status_cache.pop(oldest,None)
            _mc_status_locks.pop(oldest,None)
        return status,False


async def db_init():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript('''
        CREATE TABLE IF NOT EXISTS config(guild_id INTEGER PRIMARY KEY, guild_name TEXT DEFAULT 'Latam Net', java TEXT, bedrock TEXT, welcome_ch INTEGER, log_ch INTEGER, ticket_cat INTEGER, staff_role INTEGER, rules TEXT, verify_role INTEGER, suggestion_ch INTEGER, autorole INTEGER, farewell_ch INTEGER, invite_ch INTEGER, boost_ch INTEGER);
        CREATE TABLE IF NOT EXISTS tickets(channel_id INTEGER PRIMARY KEY, guild_id INTEGER, owner_id INTEGER, kind TEXT, claimed_by INTEGER, created REAL);
        CREATE TABLE IF NOT EXISTS warns(id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER, user_id INTEGER, moderator_id INTEGER, reason TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS poll_votes(message_id INTEGER, user_id INTEGER, choice INTEGER, PRIMARY KEY(message_id,user_id));
        CREATE TABLE IF NOT EXISTS suggestion_votes(message_id INTEGER, user_id INTEGER, choice INTEGER, PRIMARY KEY(message_id,user_id));
        CREATE TABLE IF NOT EXISTS invite_totals(guild_id INTEGER, inviter_id INTEGER, joins INTEGER DEFAULT 0, PRIMARY KEY(guild_id,inviter_id));
        ''')
        cur = await db.execute('PRAGMA table_info(config)')
        columns = {row[1] for row in await cur.fetchall()}
        for name in ('suggestion_ch', 'autorole', 'farewell_ch', 'invite_ch', 'boost_ch'):
            if name not in columns:
                await db.execute(f'ALTER TABLE config ADD COLUMN {name} INTEGER')
        await db.commit()

async def get_config(gid):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute('SELECT guild_name,java,bedrock,welcome_ch,log_ch,ticket_cat,staff_role,rules,verify_role,suggestion_ch,autorole,farewell_ch,invite_ch,boost_ch FROM config WHERE guild_id=?', (gid,))
        row = await cur.fetchone()
    if row is None: return ('Latam Net', None, None, None, None, None, None, None, None, None, None, None, None, None)
    return row

async def set_config(gid, field, value):
    allowed = {'guild_name','java','bedrock','welcome_ch','log_ch','ticket_cat','staff_role','rules','verify_role','suggestion_ch','autorole','farewell_ch','invite_ch','boost_ch'}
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

class PollView(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)
    async def cast(self, interaction, choice):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute('INSERT INTO poll_votes(message_id,user_id,choice) VALUES(?,?,?) ON CONFLICT(message_id,user_id) DO UPDATE SET choice=excluded.choice',(interaction.message.id,interaction.user.id,choice))
            cur=await db.execute('SELECT choice,COUNT(*) FROM poll_votes WHERE message_id=? GROUP BY choice',(interaction.message.id,))
            counts=dict(await cur.fetchall())
        embed=interaction.message.embeds[0]
        embed.set_field_at(0,name='👍 Sí',value=str(counts.get(1,0)),inline=True)
        embed.set_field_at(1,name='👎 No',value=str(counts.get(0,0)),inline=True)
        await interaction.response.edit_message(embed=embed,view=self)
    @discord.ui.button(label='Sí',emoji='👍',style=discord.ButtonStyle.success,custom_id='latam:poll:yes')
    async def yes(self,interaction,button): await self.cast(interaction,1)
    @discord.ui.button(label='No',emoji='👎',style=discord.ButtonStyle.danger,custom_id='latam:poll:no')
    async def no(self,interaction,button): await self.cast(interaction,0)

class SuggestionView(discord.ui.View):
    def __init__(self): super().__init__(timeout=None)
    async def cast(self, interaction, choice):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute('INSERT INTO suggestion_votes(message_id,user_id,choice) VALUES(?,?,?) ON CONFLICT(message_id,user_id) DO UPDATE SET choice=excluded.choice',(interaction.message.id,interaction.user.id,choice))
            cur=await db.execute('SELECT choice,COUNT(*) FROM suggestion_votes WHERE message_id=? GROUP BY choice',(interaction.message.id,))
            counts=dict(await cur.fetchall())
        embed=interaction.message.embeds[0]
        embed.set_field_at(0,name='👍 Apoyos',value=str(counts.get(1,0)),inline=True)
        embed.set_field_at(1,name='👎 En contra',value=str(counts.get(0,0)),inline=True)
        await interaction.response.edit_message(embed=embed,view=self)
    @discord.ui.button(label='Apoyar',emoji='👍',style=discord.ButtonStyle.success,custom_id='latam:suggestion:up')
    async def up(self,interaction,button): await self.cast(interaction,1)
    @discord.ui.button(label='No apoyar',emoji='👎',style=discord.ButtonStyle.secondary,custom_id='latam:suggestion:down')
    async def down(self,interaction,button): await self.cast(interaction,0)

async def refresh_invite_cache(guild):
    """Snapshot invite counters for the next join; requires Manage Server permission."""
    try:
        invites = await guild.invites()
        bot.invite_cache[guild.id] = {invite.code: invite.uses or 0 for invite in invites}
    except (discord.Forbidden, discord.HTTPException):
        bot.invite_cache[guild.id] = None

@bot.event
async def on_ready():
    await bot.change_presence(
        status=discord.Status.dnd,
        activity=discord.Game(name='latamnet.nyxelis.tech puerto:25720'),
    )
    for guild in bot.guilds:
        await refresh_invite_cache(guild)
    print(f'Latam Bot conectado como {bot.user}; invitaciones sincronizadas donde hay permiso.')

@bot.event
async def on_invite_create(invite):
    cache=bot.invite_cache.get(invite.guild.id)
    if cache is not None:
        cache[invite.code]=invite.uses or 0

@bot.event
async def on_invite_delete(invite):
    cache=bot.invite_cache.get(invite.guild.id)
    if cache is not None:
        cache.pop(invite.code,None)

@bot.event
async def on_member_join(member):
    # When someone joins the staff-team server, DM the configured recipient
    # with their highest role in the main server (if they are also a member).
    if member.guild.id == STAFF_TEAM_GUILD_ID:
        main_guild = bot.get_guild(MAIN_GUILD_ID)
        rank_label = 'No se encontró en el servidor principal.'
        staff_status = 'No se pudo verificar si es staff.'
        alert_title = '⚠️ Ingreso al equipo de staff: verificación pendiente'
        if main_guild is not None:
            try:
                main_member = main_guild.get_member(member.id)
                if main_member is None:
                    main_member = await main_guild.fetch_member(member.id)
                roles = [role for role in main_member.roles if not role.is_default()]
                rank_label = roles[-1].name if roles else 'Sin rango asignado (solo @everyone).'
                perms = main_member.guild_permissions
                staff_terms = ('staff', 'admin', 'administrador', 'moderador', 'moderation', 'mod', 'helper', 'ayudante', 'soporte', 'support', 'owner', 'dueño')
                role_name_match = any(any(term in role.name.casefold() for term in staff_terms) for role in roles)
                permission_match = any((
                    perms.administrator, perms.manage_guild, perms.manage_roles,
                    perms.manage_channels, perms.manage_messages, perms.kick_members,
                    perms.ban_members, perms.moderate_members
                ))
                is_staff = role_name_match or permission_match
                staff_status = '✅ Detectado como staff por sus permisos.' if is_staff else '🚨 No tiene permisos de staff detectables: posible intruso.'
                alert_title = '👋 Entró un miembro de staff' if is_staff else '🚨 Entró un intruso al equipo de staff'
            except discord.NotFound:
                rank_label = 'No es miembro del servidor principal.'
                staff_status = '🚨 No pertenece al servidor principal: intruso.'
                alert_title = '🚨 Entró un intruso al equipo de staff'
            except (discord.Forbidden, discord.HTTPException):
                rank_label = 'No se pudo consultar su rango (revisa Server Members Intent y acceso del bot a ambos servidores).'
                staff_status = 'Verificación pendiente; no se puede confirmar si es staff.'
                alert_title = '⚠️ Ingreso al equipo de staff: verificación pendiente'
        else:
            rank_label = 'El bot no está conectado al servidor principal.'
            alert_title = '⚠️ Ingreso al equipo de staff: verificación pendiente'
        try:
            alert_user = bot.get_user(STAFF_ALERT_USER_ID) or await bot.fetch_user(STAFF_ALERT_USER_ID)
            embed = discord.Embed(
                title=alert_title,
                description=f'**Usuario:** {member} (`{member.id}`)\n**Servidor:** {member.guild.name}\n**Rango más alto en Latam Net El Principal:** {rank_label}\n**Estado:** {staff_status}',
                color=BRAND,
                timestamp=discord.utils.utcnow()
            )
            embed.set_thumbnail(url=member.display_avatar.url)
            await alert_user.send(embed=embed)
        except (discord.Forbidden, discord.HTTPException) as exc:
            print(f'No se pudo enviar DM de ingreso de staff a {STAFF_ALERT_USER_ID}: {exc!r}')

    cfg=await get_config(member.guild.id)
    auto_role=member.guild.get_role(cfg[10]) if cfg[10] else None
    if auto_role:
        try: await member.add_roles(auto_role,reason='Rol automático de Latam Bot')
        except discord.HTTPException: pass

    used_invite=None
    cache=bot.invite_cache.get(member.guild.id)
    if cache is not None:
        try:
            invites=await member.guild.invites()
            for invite in invites:
                old_uses=cache.get(invite.code,0)
                new_uses=invite.uses or 0
                if new_uses>old_uses:
                    used_invite=invite
                    break
            bot.invite_cache[member.guild.id]={invite.code:invite.uses or 0 for invite in invites}
        except (discord.Forbidden,discord.HTTPException):
            bot.invite_cache[member.guild.id]=None

    invite_desc='No se pudo identificar (permisos o invitación personalizada).'
    inviter_total=None
    if used_invite:
        code=used_invite.code
        inviter=used_invite.inviter
        invite_desc=f'`{code}` · usos de este enlace: **{used_invite.uses or 0}**'
        if inviter:
            async with aiosqlite.connect(DB_PATH) as db:
                await db.execute('INSERT INTO invite_totals(guild_id,inviter_id,joins) VALUES(?,?,1) ON CONFLICT(guild_id,inviter_id) DO UPDATE SET joins=joins+1',(member.guild.id,inviter.id))
                cur=await db.execute('SELECT joins FROM invite_totals WHERE guild_id=? AND inviter_id=?',(member.guild.id,inviter.id))
                inviter_total=(await cur.fetchone())[0]
                await db.commit()
            invite_desc=f'Invitó: {inviter.mention}\nEnlace: `{code}` · usos del enlace: **{used_invite.uses or 0}** · miembros identificados con sus invitaciones: **{inviter_total}**'

    welcome_channel=member.guild.get_channel(cfg[3]) if cfg[3] else None
    if welcome_channel:
        e=discord.Embed(title=f'¡Bienvenido/a a {cfg[0]}! ⛏️',description=f'Hola {member.mention}, qué bueno verte por aquí. Revisa las reglas y disfruta el servidor.',color=GREEN)
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name='Miembro',value=f'{member} · {member.mention}',inline=False)
        e.add_field(name='Miembros en Discord',value=str(member.guild.member_count or '—'),inline=True)
        e.add_field(name='Invitación usada',value=invite_desc[:1000],inline=False)
        footer(e,cfg[0])
        await welcome_channel.send(embed=e,allowed_mentions=discord.AllowedMentions(users=True,roles=False,everyone=False))

    invite_channel=member.guild.get_channel(cfg[12]) if cfg[12] else None
    if invite_channel:
        e=discord.Embed(title='🔗 Invitación registrada',description=f'{member.mention} se unió.',color=BRAND)
        e.add_field(name='Invitación usada',value=invite_desc[:1000],inline=False)
        footer(e,cfg[0]); await invite_channel.send(embed=e,allowed_mentions=discord.AllowedMentions(users=True,roles=False,everyone=False))

    account_age=(discord.utils.utcnow()-member.created_at).days
    await send_log(member.guild,'📥 Nuevo miembro',f'{member.mention} se unió. Cuenta creada hace {account_age} días.',GREEN)

@bot.event
async def on_member_remove(member):
    cfg=await get_config(member.guild.id)
    channel=member.guild.get_channel(cfg[11]) if cfg[11] else None
    if channel:
        e=discord.Embed(title='Un miembro ha salido',description=f'{member.mention} (`{member.id}`) abandonó **{member.guild.name}**.',color=RED)
        e.add_field(name='Miembros restantes',value=str(member.guild.member_count or '—'),inline=True)
        footer(e,cfg[0])
        await channel.send(embed=e,allowed_mentions=discord.AllowedMentions(users=True,roles=False,everyone=False))
    await send_log(member.guild,'👋 Miembro salió',f'{member.mention} (`{member.id}`) abandonó {member.guild.name}.',RED)

@bot.event
async def on_member_update(before,after):
    started=before.premium_since is None and after.premium_since is not None
    ended=before.premium_since is not None and after.premium_since is None
    if not (started or ended): return
    cfg=await get_config(after.guild.id)
    channel=after.guild.get_channel(cfg[13]) if cfg[13] else None
    if not channel: return
    if started:
        title='🚀 ¡Nuevo boost!'
        description=f'¡Gracias {after.mention} por apoyar a **{after.guild.name}** con un boost! 💜'
        color=0xF47FFF
    else:
        title='💜 Boost finalizado'
        description=f'El boost de {after.mention} ya no está activo. ¡Gracias por haber apoyado a **{after.guild.name}**!'
        color=BRAND
    e=discord.Embed(title=title,description=description,color=color)
    e.add_field(name='Boosts actuales',value=str(after.guild.premium_subscription_count or 0),inline=True)
    footer(e,cfg[0])
    await channel.send(embed=e,allowed_mentions=discord.AllowedMentions(users=True,roles=False,everyone=False))
    await send_log(after.guild,title,description,color)

@bot.event
async def on_guild_join(guild):
    await refresh_invite_cache(guild)

@bot.event
async def on_guild_remove(guild):
    bot.invite_cache.pop(guild.id,None)
@bot.event
async def on_message_delete(message):
    if message.guild and not message.author.bot: await send_log(message.guild,'🗑️ Mensaje eliminado',f'Autor: {message.author.mention}\nCanal: {message.channel.mention}\nContenido: {(message.content or "(sin texto)")[:1800]}',GOLD)
@bot.event
async def on_message_edit(before,after):
    if after.guild and not after.author.bot and before.content!=after.content:
        await send_log(after.guild,'✏️ Mensaje editado',f'Autor: {after.author.mention}\nCanal: {after.channel.mention}\nAntes: {(before.content or "(sin texto)")[:800]}\nDespués: {(after.content or "(sin texto)")[:800]}',GOLD)

@bot.tree.command(name='ayuda',description='Muestra las funciones de Latam Bot')
async def ayuda(i:discord.Interaction):
    cfg=await get_config(i.guild.id)
    e=discord.Embed(title=f'Latam Bot v{BOT_VERSION} • {cfg[0]}',description='**Minecraft y tienda**\n`/minecraft` (20 subcomandos) · `/ip` · `/estado` · `/jugadores` · `/shop` / `!shop`\n**Discord Latam Net**\n`/comunidad` (20 subcomandos)\n**Invitaciones**\n`/invite` (elige duración y usos) · `!invite 1d 5`\n**Nuevos comandos (20)**\n`/avatar` · `/userinfo` · `/roleinfo` · `/channelinfo` · `/botinfo` · `/ping` · `/dado` · `/moneda` · `/elegir` · `/8ball` · `/calcular` · `/mayusculas` · `/minusculas` · `/invertir` · `/contar` · `/abrazo` · `/ship` · `/top_invites` · `/boosters` · `/emojis`\n\n**Comunidad**\n`/reglas` · `/ticket` · `/verificar` · `/sugerencia` · `/encuesta` · `/perfil` · `/serverinfo`\n\n**Staff y moderación**\n`/warn` · `/advertencias` · `/clear` o `/limpiar` (hasta 5,000) · `/timeout` · `/expulsar` · `/banear` · `/bloquear` · `/desbloquear` · `/slowmode` · `/anunciar` · `/tickets_abiertos`\n\n**Configuración (admin)**\n`/configuracion` · `/configurar_ip` · `/configurar_bienvenida` · `/configurar_registros` · `/configurar_tickets` · `/configurar_verificacion` · `/configurar_reglas` · `/configurar_sugerencias` · `/configurar_autorol` · `/configurar_despedidas` · `/configurar_invitaciones` · `/configurar_boosts` · `/configurar_nombre` · `/panel_tickets`',color=BRAND)
    await i.response.send_message(embed=footer(e,cfg[0]),ephemeral=True)

SHOP_URL = 'https://latam-shop.vercel.app'
INVITE_DURATIONS = {'1h': 3600, '6h': 21600, '12h': 43200, '1d': 86400, '7d': 604800, 'never': 0}
INVITE_DURATION_LABELS = {'1h': '1 hora', '6h': '6 horas', '12h': '12 horas', '1d': '1 día', '7d': '7 días', 'never': 'Sin vencimiento'}
INVITE_USES = {1: '1 uso', 5: '5 usos', 10: '10 usos', 25: '25 usos', 50: '50 usos', 100: '100 usos', 0: 'Ilimitados'}

async def create_user_invite(channel, user, duration_code, max_uses):
    if isinstance(channel,discord.Thread):
        channel=channel.parent
    if duration_code not in INVITE_DURATIONS:
        raise ValueError('Duración inválida')
    if max_uses not in INVITE_USES:
        raise ValueError('Cantidad de usos inválida')
    permissions = channel.permissions_for(user)
    if not permissions.create_instant_invite:
        raise PermissionError('No tienes permiso para crear invitaciones en ese canal.')
    try:
        invite = await channel.create_invite(
            max_age=INVITE_DURATIONS[duration_code],
            max_uses=max_uses,
            unique=True,
            reason=f'Invitación creada por {user} desde Latam Bot',
        )
    except discord.Forbidden as exc:
        raise PermissionError('Al bot le falta el permiso Crear invitación en ese canal.') from exc
    return invite

@bot.tree.command(name='shop',description='Abre Latam Shop')
async def shop_slash(i:discord.Interaction):
    cfg=await get_config(i.guild.id)
    embed=discord.Embed(title='Latam Shop',url=SHOP_URL,description=f'[Abre la tienda oficial de Latam Net]({SHOP_URL})',color=BRAND)
    embed.set_footer(text=f'{cfg[0]} • Latam Bot')
    await i.response.send_message(embed=embed)

@bot.command(name='shop')
async def shop_prefix(ctx:commands.Context):
    cfg=await get_config(ctx.guild.id) if ctx.guild else None
    guild_name=cfg[0] if cfg else 'Latam Net'
    embed=discord.Embed(title='Latam Shop',url=SHOP_URL,description=f'[Abre la tienda oficial de Latam Net]({SHOP_URL})',color=BRAND)
    embed.set_footer(text=f'{guild_name} • Latam Bot')
    await ctx.send(embed=embed)

@bot.tree.command(name='invite',description='Crea una invitación para este canal')
@app_commands.choices(duracion=[app_commands.Choice(name=label,value=code) for code,label in INVITE_DURATION_LABELS.items()])
@app_commands.choices(usos=[app_commands.Choice(name=label,value=value) for value,label in INVITE_USES.items()])
@app_commands.describe(duracion='Cuánto tiempo será válida',usos='Cuántas veces se podrá usar')
async def invite_slash(i:discord.Interaction,duracion:app_commands.Choice[str],usos:app_commands.Choice[int]):
    if not isinstance(i.channel,(discord.TextChannel,discord.Thread,discord.VoiceChannel,discord.StageChannel)):
        return await i.response.send_message('No puedo crear una invitación en este canal.',ephemeral=True)
    try:
        invite=await create_user_invite(i.channel,i.user,duracion.value,usos.value)
    except PermissionError as exc:
        return await i.response.send_message(str(exc),ephemeral=True)
    except discord.HTTPException:
        return await i.response.send_message('Discord no pudo crear la invitación. Revisa los permisos del canal e intenta otra vez.',ephemeral=True)
    embed=discord.Embed(title='🔗 Invitación creada',description=f'[Usar invitación]({invite.url})',color=BRAND)
    embed.add_field(name='Duración',value=INVITE_DURATION_LABELS[duracion.value],inline=True)
    embed.add_field(name='Usos máximos',value=INVITE_USES[usos.value],inline=True)
    embed.add_field(name='Canal',value=i.channel.mention,inline=True)
    await i.response.send_message(embed=footer(embed,(await get_config(i.guild.id))[0]),ephemeral=True)

@bot.command(name='invite')
async def invite_prefix(ctx:commands.Context,duracion:str='1d',usos:int=0):
    if ctx.guild is None or not isinstance(ctx.channel,(discord.TextChannel,discord.Thread,discord.VoiceChannel,discord.StageChannel)):
        return await ctx.reply('Este comando solo funciona en un canal de servidor.')
    duration_aliases={'1h':'1h','1hora':'1h','6h':'6h','6horas':'6h','12h':'12h','12horas':'12h','1d':'1d','1dia':'1d','1día':'1d','7d':'7d','7dias':'7d','7días':'7d','never':'never','nunca':'never','infinito':'never'}
    duration_code=duration_aliases.get(duracion.lower())
    if duration_code is None:
        return await ctx.reply('Duración inválida. Usa `1h`, `6h`, `12h`, `1d`, `7d` o `never`.')
    if usos not in INVITE_USES:
        return await ctx.reply('Usos inválidos. Usa `1`, `5`, `10`, `25`, `50`, `100` o `0` para ilimitados.')
    try:
        invite=await create_user_invite(ctx.channel,ctx.author,duration_code,usos)
    except PermissionError as exc:
        return await ctx.reply(str(exc))
    except discord.HTTPException:
        return await ctx.reply('Discord no pudo crear la invitación. Revisa los permisos del canal e intenta otra vez.')
    embed=discord.Embed(title='🔗 Invitación creada',description=f'[Usar invitación]({invite.url})',color=BRAND)
    embed.add_field(name='Duración',value=INVITE_DURATION_LABELS[duration_code],inline=True)
    embed.add_field(name='Usos máximos',value=INVITE_USES[usos],inline=True)
    embed.add_field(name='Canal',value=ctx.channel.mention,inline=True)
    await ctx.reply(embed=footer(embed,(await get_config(ctx.guild.id))[0]),mention_author=False)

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
        status,from_cache=await cached_mc_status(address,edition)
        e=discord.Embed(title=f'{cfg[0]} • Minecraft {edition}',description='🟢 **En línea**',color=GREEN)
        if from_cache: e.set_footer(text=f'{cfg[0]} • Resultado reciente en caché')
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
@app_commands.checks.cooldown(1,10,key=lambda i:i.user.id)
@app_commands.choices(edicion=[app_commands.Choice(name='Java',value='Java'),app_commands.Choice(name='Bedrock',value='Bedrock')])
async def estado(i:discord.Interaction,edicion:app_commands.Choice[str]): await command_status(i,edicion.value)

@bot.tree.command(name='jugadores',description='Muestra cuántos jugadores están conectados')
@app_commands.checks.cooldown(1,10,key=lambda i:i.user.id)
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

@bot.tree.command(name='configuracion',description='Muestra la configuración actual del bot')
@app_commands.default_permissions(administrator=True)
async def configuracion(i:discord.Interaction):
    cfg=await get_config(i.guild.id)
    def mention(cid): return f'<#{cid}>' if cid else 'Sin configurar'
    e=discord.Embed(title='Configuración de Latam Bot',color=BRAND)
    e.add_field(name='Nombre',value=cfg[0],inline=True); e.add_field(name='Java',value=cfg[1] or 'Sin configurar',inline=True); e.add_field(name='Bedrock',value=cfg[2] or 'Sin configurar',inline=True)
    e.add_field(name='Bienvenidas',value=mention(cfg[3]),inline=True); e.add_field(name='Registros',value=mention(cfg[4]),inline=True); e.add_field(name='Categoría tickets',value=mention(cfg[5]),inline=True)
    e.add_field(name='Rol staff',value=f'<@&{cfg[6]}>' if cfg[6] else 'Administradores',inline=True); e.add_field(name='Rol verificación',value=f'<@&{cfg[8]}>' if cfg[8] else 'Desactivada',inline=True); e.add_field(name='Sugerencias',value=f'<#{cfg[9]}>' if cfg[9] else 'Canal actual',inline=True); e.add_field(name='Rol automático',value=f'<@&{cfg[10]}>' if cfg[10] else 'Desactivado',inline=True)
    e.add_field(name='Despedidas',value=f'<#{cfg[11]}>' if cfg[11] else 'Desactivadas',inline=True); e.add_field(name='Invitaciones',value=f'<#{cfg[12]}>' if cfg[12] else 'Desactivadas',inline=True); e.add_field(name='Boosts',value=f'<#{cfg[13]}>' if cfg[13] else 'Desactivados',inline=True)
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

@bot.tree.command(name='configurar_despedidas',description='Define el canal de despedidas; sin canal las desactiva (admin)')
@app_commands.default_permissions(administrator=True)
async def configurar_despedidas(i:discord.Interaction,canal:discord.TextChannel|None=None):
    await set_config(i.guild.id,'farewell_ch',canal.id if canal else None)
    await i.response.send_message(f'✅ Despedidas en {canal.mention}.' if canal else '✅ Despedidas desactivadas.',ephemeral=True)

@bot.tree.command(name='configurar_invitaciones',description='Define el canal de registros de invitaciones; sin canal los desactiva (admin)')
@app_commands.default_permissions(administrator=True)
async def configurar_invitaciones(i:discord.Interaction,canal:discord.TextChannel|None=None):
    await set_config(i.guild.id,'invite_ch',canal.id if canal else None)
    await i.response.send_message(f'✅ Registros de invitaciones en {canal.mention}.' if canal else '✅ Registros de invitaciones desactivados.',ephemeral=True)

@bot.tree.command(name='configurar_boosts',description='Define el canal de avisos de boosts; sin canal los desactiva (admin)')
@app_commands.default_permissions(administrator=True)
async def configurar_boosts(i:discord.Interaction,canal:discord.TextChannel|None=None):
    await set_config(i.guild.id,'boost_ch',canal.id if canal else None)
    await i.response.send_message(f'✅ Avisos de boosts en {canal.mention}.' if canal else '✅ Avisos de boosts desactivados.',ephemeral=True)

@bot.tree.command(name='invitaciones',description='Consulta invitaciones registradas para un usuario')
@app_commands.default_permissions(manage_guild=True)
async def invitaciones(i:discord.Interaction,miembro:discord.Member|None=None):
    target=miembro or i.user
    async with aiosqlite.connect(DB_PATH) as db:
        cur=await db.execute('SELECT joins FROM invite_totals WHERE guild_id=? AND inviter_id=?',(i.guild.id,target.id))
        row=await cur.fetchone()
    total=row[0] if row else 0
    await i.response.send_message(f'🔗 **{target.display_name}** tiene **{total}** invitación(es) identificada(s) desde que Latam Bot empezó a registrarlas.',ephemeral=True)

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

async def clear_messages(interaction:discord.Interaction,cantidad:int):
    if not isinstance(interaction.channel,(discord.TextChannel,discord.Thread)):
        return await interaction.response.send_message('Este comando solo funciona en canales de texto.',ephemeral=True)
    await interaction.response.defer(ephemeral=True,thinking=True)
    try:
        deleted=await interaction.channel.purge(limit=cantidad,bulk=True,reason=f'Limpieza solicitada por {interaction.user} ({interaction.user.id})')
    except discord.Forbidden:
        return await interaction.followup.send('No tengo permiso para gestionar mensajes o leer el historial de este canal.',ephemeral=True)
    except discord.HTTPException:
        return await interaction.followup.send('Discord no pudo completar la limpieza. Prueba con una cantidad menor.',ephemeral=True)
    await interaction.followup.send(f'🧹 Eliminé **{len(deleted)}** mensajes (límite solicitado: {cantidad}). Discord puede tardar más con cantidades grandes.',ephemeral=True)
    await send_log(interaction.guild,'🧹 Mensajes eliminados',f'{interaction.user.mention} eliminó {len(deleted)} mensajes en {interaction.channel.mention}. Límite solicitado: {cantidad}.',GOLD)

@bot.tree.command(name='clear',description='Elimina hasta 5,000 mensajes de este canal (staff)')
@app_commands.default_permissions(manage_messages=True)
@app_commands.describe(cantidad='Cantidad entre 1 y 5000')
async def clear_cmd(i:discord.Interaction,cantidad:app_commands.Range[int,1,5000]):
    await clear_messages(i,cantidad)

@bot.tree.command(name='limpiar',description='Elimina hasta 5,000 mensajes de este canal (staff)')
@app_commands.default_permissions(manage_messages=True)
@app_commands.describe(cantidad='Cantidad entre 1 y 5000')
async def limpiar(i:discord.Interaction,cantidad:app_commands.Range[int,1,5000]):
    await clear_messages(i,cantidad)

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

@bot.tree.command(name='perfil',description='Muestra el perfil y actividad de un miembro de Discord')
async def perfil(i:discord.Interaction,miembro:discord.Member|None=None):
    member=miembro or i.user
    e=discord.Embed(title=f'Perfil de {member.display_name}',color=BRAND)
    e.set_thumbnail(url=member.display_avatar.url)
    e.add_field(name='Cuenta creada',value=discord.utils.format_dt(member.created_at,'D'),inline=True)
    e.add_field(name='Entró al servidor',value=discord.utils.format_dt(member.joined_at,'D') if member.joined_at else 'No disponible',inline=True)
    roles=[r.mention for r in reversed(member.roles) if not r.is_default()]
    e.add_field(name=f'Roles ({len(roles)})',value=' '.join(roles[:15]) if roles else 'Sin roles',inline=False)
    await i.response.send_message(embed=footer(e,(await get_config(i.guild.id))[0]))

@bot.tree.command(name='serverinfo',description='Muestra información y estadísticas de este Discord')
async def serverinfo(i:discord.Interaction):
    g=i.guild; cfg=await get_config(g.id)
    e=discord.Embed(title=f'🏰 {g.name}',color=BRAND)
    if g.icon: e.set_thumbnail(url=g.icon.url)
    e.add_field(name='Miembros',value=str(g.member_count or '—'),inline=True)
    e.add_field(name='Canales',value=str(len(g.channels)),inline=True)
    e.add_field(name='Roles',value=str(len(g.roles)),inline=True)
    e.add_field(name='Creado',value=discord.utils.format_dt(g.created_at,'D'),inline=True)
    e.add_field(name='Dueño',value=f'<@{g.owner_id}>',inline=True)
    e.add_field(name='Minecraft',value=('Java configurado' if cfg[1] else 'Java sin configurar')+' · '+('Bedrock configurado' if cfg[2] else 'Bedrock sin configurar'),inline=False)
    await i.response.send_message(embed=footer(e,cfg[0]))

@bot.tree.command(name='encuesta',description='Publica una encuesta Sí/No en este canal')
@app_commands.default_permissions(manage_messages=True)
async def encuesta(i:discord.Interaction,pregunta:str):
    e=discord.Embed(title='📊 Encuesta',description=pregunta[:3500],color=BRAND,timestamp=discord.utils.utcnow())
    e.add_field(name='👍 Sí',value='0',inline=True); e.add_field(name='👎 No',value='0',inline=True)
    e.set_footer(text=f'Encuesta creada por {i.user.display_name} • Puedes cambiar tu voto')
    msg=await i.channel.send(embed=e,view=PollView())
    await i.response.send_message(f'Encuesta publicada: {msg.jump_url}',ephemeral=True)

@bot.tree.command(name='sugerencia',description='Envía una sugerencia para la comunidad')
@app_commands.describe(texto='Describe tu idea para Latam Net')
async def sugerencia(i:discord.Interaction,texto:str):
    cfg=await get_config(i.guild.id); channel=i.guild.get_channel(cfg[9]) if cfg[9] else i.channel
    e=discord.Embed(title='💡 Nueva sugerencia',description=texto[:3500],color=BRAND,timestamp=discord.utils.utcnow())
    e.add_field(name='👍 Apoyos',value='0',inline=True); e.add_field(name='👎 En contra',value='0',inline=True)
    e.set_author(name=i.user.display_name,icon_url=i.user.display_avatar.url)
    msg=await channel.send(embed=footer(e,cfg[0]),view=SuggestionView())
    await i.response.send_message(f'✅ Tu sugerencia quedó publicada en {channel.mention}.',ephemeral=True)
    await send_log(i.guild,'💡 Sugerencia enviada',f'{i.user.mention} publicó una sugerencia: {msg.jump_url}',GREEN)

@bot.tree.command(name='anunciar',description='Publica un anuncio oficial en un canal (admin)')
@app_commands.default_permissions(administrator=True)
async def anunciar(i:discord.Interaction,canal:discord.TextChannel,titulo:str,texto:str):
    e=discord.Embed(title=titulo[:250],description=texto[:4000],color=BRAND,timestamp=discord.utils.utcnow())
    if i.guild.icon: e.set_author(name=i.guild.name,icon_url=i.guild.icon.url)
    else: e.set_author(name=i.guild.name)
    msg=await canal.send(embed=e,allowed_mentions=discord.AllowedMentions.none())
    await i.response.send_message(f'📣 Anuncio publicado en {canal.mention}: {msg.jump_url}',ephemeral=True)
    await send_log(i.guild,'📣 Anuncio publicado',f'{i.user.mention} publicó en {canal.mention}.',GREEN)

@bot.tree.command(name='configurar_sugerencias',description='Define el canal para publicar sugerencias (admin)')
@app_commands.default_permissions(administrator=True)
async def configurar_sugerencias(i:discord.Interaction,canal:discord.TextChannel):
    await set_config(i.guild.id,'suggestion_ch',canal.id)
    await i.response.send_message(f'✅ Las sugerencias se publicarán en {canal.mention}.',ephemeral=True)

@bot.tree.command(name='configurar_autorol',description='Configura el rol que recibirán los miembros nuevos; omite rol para apagar (admin)')
@app_commands.default_permissions(administrator=True)
async def configurar_autorol(i:discord.Interaction,rol:discord.Role|None=None):
    if rol and rol>=i.guild.me.top_role: return await i.response.send_message('Mueve mi rol por encima del rol automático para poder asignarlo.',ephemeral=True)
    await set_config(i.guild.id,'autorole',rol.id if rol else None)
    await i.response.send_message(f'✅ Rol automático: {rol.mention}.' if rol else '✅ Rol automático desactivado.',ephemeral=True)

@bot.tree.command(name='bloquear',description='Cierra este canal para usuarios comunes (moderación)')
@app_commands.default_permissions(manage_channels=True)
async def bloquear(i:discord.Interaction):
    ow=i.channel.overwrites_for(i.guild.default_role); ow.send_messages=False
    await i.channel.set_permissions(i.guild.default_role,overwrite=ow,reason=f'Canal bloqueado por {i.user}')
    await i.response.send_message('🔒 Canal bloqueado para @everyone.')
    await send_log(i.guild,'🔒 Canal bloqueado',f'{i.user.mention} bloqueó {i.channel.mention}.',GOLD)

@bot.tree.command(name='desbloquear',description='Vuelve a permitir mensajes en este canal (moderación)')
@app_commands.default_permissions(manage_channels=True)
async def desbloquear(i:discord.Interaction):
    ow=i.channel.overwrites_for(i.guild.default_role); ow.send_messages=None
    await i.channel.set_permissions(i.guild.default_role,overwrite=ow,reason=f'Canal desbloqueado por {i.user}')
    await i.response.send_message('🔓 Se restauró el permiso de @everyone en este canal.')
    await send_log(i.guild,'🔓 Canal desbloqueado',f'{i.user.mention} desbloqueó {i.channel.mention}.',GREEN)

@bot.tree.command(name='slowmode',description='Configura el modo lento de este canal (moderación)')
@app_commands.default_permissions(manage_channels=True)
@app_commands.describe(segundos='0 para desactivar; máximo 21600 segundos')
async def slowmode(i:discord.Interaction,segundos:app_commands.Range[int,0,21600]):
    await i.channel.edit(slowmode_delay=segundos,reason=f'Modo lento configurado por {i.user}')
    await i.response.send_message('Modo lento desactivado.' if segundos==0 else f'🐢 Modo lento: {segundos} segundos entre mensajes.')

@bot.tree.command(name='tickets_abiertos',description='Muestra los tickets abiertos en este servidor (staff)')
@app_commands.default_permissions(manage_channels=True)
async def tickets_abiertos(i:discord.Interaction):
    async with aiosqlite.connect(DB_PATH) as db:
        cur=await db.execute('SELECT channel_id,owner_id,kind,claimed_by,created FROM tickets WHERE guild_id=? ORDER BY created',(i.guild.id,)); rows=await cur.fetchall()
    if not rows: return await i.response.send_message('No hay tickets abiertos.',ephemeral=True)
    lines=[]
    for cid,owner,kind,claimed,created in rows[:30]:
        lines.append(f'<#{cid}> · {kind} · <@{owner}>'+ (f' · staff: <@{claimed}>' if claimed else ' · sin asignar')+f' · <t:{int(created)}:R>')
    await i.response.send_message(embed=discord.Embed(title=f'🎫 Tickets abiertos ({len(rows)})',description='\n'.join(lines),color=BRAND),ephemeral=True)

@bot.tree.command(name='latencia',description='Comprueba si Latam Bot responde')
async def latencia(i:discord.Interaction): await i.response.send_message(f'🏓 Latam Bot responde. Latencia: {round(bot.latency*1000)} ms.',ephemeral=True)

@bot.tree.command(name='version',description='Muestra la versión y mejoras de Latam Bot')
async def version_cmd(i:discord.Interaction):
    e=discord.Embed(title=f'Latam Bot v{BOT_VERSION}',description='**Comunidad y estabilidad**\n• Estado de Minecraft con timeout y caché breve para reducir pings repetidos.\n• Comandos `/minecraft` y `/comunidad` agrupados y validados en cada publicación.\n• Versión y pruebas de grupos disponibles para el equipo.',color=BRAND)
    e.add_field(name='Servidor Minecraft',value='`latamnet.nyxelis.tech` · puerto `25720`',inline=False)
    await i.response.send_message(embed=e,ephemeral=True)

@bot.tree.error
async def app_command_error(interaction:discord.Interaction,error:app_commands.AppCommandError):
    if isinstance(error,app_commands.CommandOnCooldown):
        message=f'Espera {error.retry_after:.1f} segundos antes de volver a intentarlo.'
    elif isinstance(error,app_commands.MissingPermissions):
        message='No tienes los permisos necesarios para usar ese comando.'
    elif isinstance(error,app_commands.BotMissingPermissions):
        message='Al bot le faltan permisos para completar esa acción; avisa al staff.'
    elif isinstance(error,app_commands.CheckFailure):
        message='No puedes usar este comando en este servidor o canal.'
    else:
        message='El comando no se pudo completar. Inténtalo de nuevo o avisa al staff.'
        if interaction.guild:
            await send_log(interaction.guild,'⚠️ Error de comando',f'Comando: `/{interaction.command.name if interaction.command else "desconocido"}`\nTipo: `{type(error).__name__}`',RED)
    try:
        if interaction.response.is_done(): await interaction.followup.send(message,ephemeral=True)
        else: await interaction.response.send_message(message,ephemeral=True)
    except discord.HTTPException:
        pass

if not TOKEN: raise SystemExit('Falta DISCORD_TOKEN; configura las variables de entorno antes de iniciar el bot.')
bot.run(TOKEN)
