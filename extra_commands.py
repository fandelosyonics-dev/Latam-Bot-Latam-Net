"""Twenty extra Latam Bot slash commands."""
import os
import aiosqlite
import discord
from discord import app_commands

BRAND = 0x30265A
DB_PATH = os.getenv('DB_PATH', 'latam_bot.db')

# 20 comandos extra de utilidad y comunidad
@app_commands.command(name='avatar',description='Muestra el avatar de un miembro')
@app_commands.guild_only()
async def avatar(i:discord.Interaction,miembro:discord.Member|None=None):
    target=miembro or i.user
    e=discord.Embed(title=f'Avatar de {target.display_name}',color=BRAND)
    e.set_image(url=target.display_avatar.url)
    e.add_field(name='Abrir imagen',value=f'[PNG]({target.display_avatar.with_format("png").url}) · [GIF]({target.display_avatar.with_format("gif").url})',inline=False)
    await i.response.send_message(embed=e)

@app_commands.command(name='userinfo',description='Muestra información de un miembro')
@app_commands.guild_only()
async def userinfo(i:discord.Interaction,miembro:discord.Member|None=None):
    m=miembro or i.user
    e=discord.Embed(title=f'👤 {m}',color=BRAND)
    e.set_thumbnail(url=m.display_avatar.url)
    e.add_field(name='ID',value=str(m.id),inline=True)
    e.add_field(name='Cuenta creada',value=discord.utils.format_dt(m.created_at,'R'),inline=True)
    e.add_field(name='Entró al servidor',value=discord.utils.format_dt(m.joined_at,'R') if m.joined_at else 'No disponible',inline=True)
    e.add_field(name='Roles',value=', '.join(r.mention for r in m.roles if not r.is_default())[:1000] or 'Ninguno',inline=False)
    await i.response.send_message(embed=e)

@app_commands.command(name='roleinfo',description='Muestra información de un rol')
@app_commands.guild_only()
async def roleinfo(i:discord.Interaction,rol:discord.Role):
    e=discord.Embed(title=f'🎭 {rol.name}',color=rol.color or BRAND)
    e.add_field(name='ID',value=str(rol.id),inline=True)
    e.add_field(name='Miembros',value=str(len(rol.members)),inline=True)
    e.add_field(name='Posición',value=str(rol.position),inline=True)
    e.add_field(name='Mencionable',value='Sí' if rol.mentionable else 'No',inline=True)
    e.add_field(name='Creado',value=discord.utils.format_dt(rol.created_at,'R'),inline=True)
    await i.response.send_message(embed=e)

@app_commands.command(name='channelinfo',description='Muestra información del canal actual')
@app_commands.guild_only()
async def channelinfo(i:discord.Interaction):
    ch=i.channel
    e=discord.Embed(title=f'📍 #{getattr(ch,"name","canal")}',color=BRAND)
    e.add_field(name='ID',value=str(ch.id),inline=True)
    e.add_field(name='Tipo',value=str(ch.type),inline=True)
    e.add_field(name='Creado',value=discord.utils.format_dt(ch.created_at,'R'),inline=True)
    if getattr(ch,'category',None): e.add_field(name='Categoría',value=ch.category.name,inline=True)
    await i.response.send_message(embed=e,ephemeral=True)

@app_commands.command(name='botinfo',description='Muestra información de Latam Bot')
async def botinfo(i:discord.Interaction):
    e=discord.Embed(title='🤖 Latam Bot',description='Asistente comunitario de Latam Net para Discord y Minecraft.',color=BRAND)
    e.add_field(name='Versión',value=__import__('version').BOT_VERSION,inline=True)
    e.add_field(name='Servidores',value=str(len(i.client.guilds)),inline=True)
    e.add_field(name='Comandos slash',value=str(len(i.client.tree.get_commands())),inline=True)
    e.add_field(name='Latencia',value=f'{round(i.client.latency*1000)} ms',inline=True)
    e.add_field(name='Python',value=__import__('platform').python_version(),inline=True)
    await i.response.send_message(embed=e,ephemeral=True)

@app_commands.command(name='ping',description='Comprueba la latencia del bot y Discord')
async def ping(i:discord.Interaction):
    await i.response.send_message(f'🏓 Pong: **{round(i.client.latency*1000)} ms** de latencia de gateway.',ephemeral=True)

@app_commands.command(name='dado',description='Lanza uno o varios dados')
@app_commands.guild_only()
async def dado(i:discord.Interaction,cantidad:app_commands.Range[int,1,10]=1,lados:app_commands.Range[int,2,1000]=6):
    import random
    results=[random.randint(1,lados) for _ in range(cantidad)]
    await i.response.send_message(f'🎲 {" + ".join(map(str,results))} = **{sum(results)}** (d{lados})')

@app_commands.command(name='moneda',description='Lanza una moneda al aire')
@app_commands.guild_only()
async def moneda(i:discord.Interaction):
    import random
    await i.response.send_message('🪙 **Cara**' if random.choice((True,False)) else '🪙 **Cruz**')

@app_commands.command(name='elegir',description='Elige al azar entre varias opciones separadas por |')
@app_commands.guild_only()
async def elegir(i:discord.Interaction,opciones:str):
    import random
    choices=[x.strip() for x in opciones.split('|') if x.strip()]
    if len(choices)<2 or len(choices)>20: return await i.response.send_message('Pon entre 2 y 20 opciones separadas por `|`.',ephemeral=True)
    await i.response.send_message(f'🎯 Elijo: **{random.choice(choices)}**')

@app_commands.command(name='8ball',description='Responde una pregunta de sí o no al azar')
@app_commands.guild_only()
async def eightball(i:discord.Interaction,pregunta:str):
    import random
    answers=['Sí, definitivamente.','Todo apunta a que sí.','Es muy probable.','No estoy seguro; pregunta después.','Mejor no contar con eso.','Todo apunta a que no.','No.']
    await i.response.send_message(f'🎱 **{random.choice(answers)}**\n*Pregunta: {pregunta[:250]}*')

@app_commands.command(name='calcular',description='Calcula una operación aritmética básica de forma segura')
@app_commands.guild_only()
async def calcular(i:discord.Interaction,operacion:str):
    import ast,operator,math
    ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.Pow:operator.pow,ast.USub:operator.neg,ast.UAdd:operator.pos}
    def ev(node):
        if isinstance(node,ast.Expression): return ev(node.body)
        if isinstance(node,ast.Constant) and type(node.value) in (int,float): return node.value
        if isinstance(node,ast.UnaryOp) and type(node.op) in ops: return ops[type(node.op)](ev(node.operand))
        if isinstance(node,ast.BinOp) and type(node.op) in ops:
            left,right=ev(node.left),ev(node.right)
            if isinstance(node.op,ast.Pow) and abs(right)>8: raise ValueError()
            result=ops[type(node.op)](left,right)
            if not math.isfinite(result) or abs(result)>10**100: raise ValueError()
            return result
        raise ValueError()
    try:
        if len(operacion)>100: raise ValueError()
        result=ev(ast.parse(operacion,mode='eval'))
        await i.response.send_message(f'🧮 `{operacion}` = **{result:g}**',ephemeral=True)
    except Exception: await i.response.send_message('No pude calcularlo. Usa solo números y `+ - * / // % **` con paréntesis.',ephemeral=True)

@app_commands.command(name='mayusculas',description='Convierte un texto a MAYÚSCULAS')
@app_commands.guild_only()
async def mayusculas(i:discord.Interaction,texto:str): await i.response.send_message(texto.upper()[:1900])

@app_commands.command(name='minusculas',description='Convierte un texto a minúsculas')
@app_commands.guild_only()
async def minusculas(i:discord.Interaction,texto:str): await i.response.send_message(texto.lower()[:1900])

@app_commands.command(name='invertir',description='Invierte el orden de los caracteres de un texto')
@app_commands.guild_only()
async def invertir(i:discord.Interaction,texto:str): await i.response.send_message(texto[::-1][:1900])

@app_commands.command(name='contar',description='Cuenta caracteres, palabras y líneas de un texto')
@app_commands.guild_only()
async def contar(i:discord.Interaction,texto:str):
    await i.response.send_message(f'📏 Caracteres: **{len(texto)}** · Palabras: **{len(texto.split())}** · Líneas: **{len(texto.splitlines())}**',ephemeral=True)

@app_commands.command(name='abrazo',description='Manda un abrazo virtual a alguien')
@app_commands.guild_only()
async def abrazo(i:discord.Interaction,miembro:discord.Member):
    await i.response.send_message(f'🫂 {i.user.mention} le manda un abrazo virtual a {miembro.mention}.',allowed_mentions=discord.AllowedMentions(users=True,roles=False,everyone=False))

@app_commands.command(name='ship',description='Calcula una compatibilidad divertida entre dos miembros')
@app_commands.guild_only()
async def ship(i:discord.Interaction,persona1:discord.Member,persona2:discord.Member):
    import hashlib
    seed=f'{i.guild.id}:{min(persona1.id,persona2.id)}:{max(persona1.id,persona2.id)}'.encode()
    percent=int.from_bytes(hashlib.sha256(seed).digest()[:2],'big')%101
    hearts='💗' * (percent//20) + '🖤' * (5-percent//20)
    await i.response.send_message(f'💘 **{persona1.display_name} + {persona2.display_name}**\n{hearts} **{percent}%** de compatibilidad (solo por diversión).')

@app_commands.command(name='top_invites',description='Muestra el ranking de invitaciones registradas')
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
async def top_invites(i:discord.Interaction):
    async with aiosqlite.connect(DB_PATH) as db:
        cur=await db.execute('SELECT inviter_id,joins FROM invite_totals WHERE guild_id=? ORDER BY joins DESC LIMIT 10',(i.guild.id,)); rows=await cur.fetchall()
    if not rows: return await i.response.send_message('Aún no hay invitaciones registradas.',ephemeral=True)
    lines=[f'**{n}.** <@{uid}> — **{joins}** entrada(s)' for n,(uid,joins) in enumerate(rows,1)]
    await i.response.send_message(embed=discord.Embed(title='🏆 Top invitadores',description='\n'.join(lines),color=BRAND))

@app_commands.command(name='boosters',description='Muestra miembros que actualmente impulsan el servidor')
@app_commands.guild_only()
async def boosters(i:discord.Interaction):
    members=[m for m in i.guild.members if m.premium_since]
    if not members: return await i.response.send_message('Este servidor no tiene boosts activos en este momento.')
    await i.response.send_message(embed=discord.Embed(title=f'🚀 Boosters ({len(members)})',description='\n'.join(f'• {m.mention} — desde {discord.utils.format_dt(m.premium_since,"D")}' for m in members[:40]),color=0xF47FFF))

@app_commands.command(name='emojis',description='Muestra los emojis personalizados del servidor')
@app_commands.guild_only()
async def emojis(i:discord.Interaction):
    if not i.guild.emojis: return await i.response.send_message('Este servidor aún no tiene emojis personalizados.',ephemeral=True)
    lines=[f'{str(e)} `:{e.name}:`' for e in i.guild.emojis[:40]]
    await i.response.send_message(embed=discord.Embed(title=f'😀 Emojis de {i.guild.name} ({len(i.guild.emojis)})',description='\n'.join(lines)[:4000],color=BRAND),ephemeral=True)


EXTRA_COMMANDS = [avatar, userinfo, roleinfo, channelinfo, botinfo, ping, dado, moneda, elegir, eightball, calcular, mayusculas, minusculas, invertir, contar, abrazo, ship, top_invites, boosters, emojis]
