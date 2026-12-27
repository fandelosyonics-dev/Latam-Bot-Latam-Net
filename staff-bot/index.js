const {
  Client,
  GatewayIntentBits,
  ActivityType,
  ChannelType,
  EmbedBuilder,
  ActionRowBuilder,
  ButtonBuilder,
  ButtonStyle,
  ModalBuilder,
  TextInputBuilder,
  TextInputStyle,
  PermissionFlagsBits,
  REST,
  Routes,
  SlashCommandBuilder
} = require('discord.js');
const fs = require('fs');
const path = require('path');
require('dotenv').config();

const MAIN_GUILD_ID = process.env.MAIN_GUILD_ID || '1556031497495122050';
const STAFF_ALERT_USER_ID = process.env.STAFF_ALERT_USER_ID || '1326657614464946280';

const requiredEnv = ['TOKEN', 'GUILD_ID', 'OWNER_ID'];
const missingEnv = requiredEnv.filter(name => !process.env[name]?.trim());
if (missingEnv.length) {
  console.error(`❌ Faltan variables requeridas en el entorno: ${missingEnv.join(', ')}`);
  process.exit(1);
}

const snowflakeEnv = ['GUILD_ID', 'OWNER_ID', 'MAIN_GUILD_ID', 'STAFF_ALERT_USER_ID'];
const invalidSnowflakes = snowflakeEnv.filter(name => !/^\d{17,20}$/.test(String(process.env[name] || (name === 'MAIN_GUILD_ID' ? MAIN_GUILD_ID : name === 'STAFF_ALERT_USER_ID' ? STAFF_ALERT_USER_ID : ''))));
if (invalidSnowflakes.length) {
  console.error(`❌ IDs de Discord no válidos: ${invalidSnowflakes.join(', ')}`);
  process.exit(1);
}

const client = new Client({
  intents: [GatewayIntentBits.Guilds, GatewayIntentBits.GuildMembers]
});

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function esOwnerAutorizado(userId) {
  return Boolean(process.env.OWNER_ID && userId === process.env.OWNER_ID.trim());
}

const DATA_FILE = path.join(__dirname, 'data.json');
const TEMP_FILE = path.join(__dirname, 'data.tmp.json');
const DEFAULT_DATA = { turnosActivos: {}, minutosTotales: {}, strikes: {}, entradasTotales: 0, salidasTotales: 0 };

function cargarDatos() {
  if (!fs.existsSync(DATA_FILE)) {
    guardarDatos(DEFAULT_DATA);
    return structuredClone(DEFAULT_DATA);
  }
  try {
    const raw = JSON.parse(fs.readFileSync(DATA_FILE, 'utf8'));
    return {
      turnosActivos: raw.turnosActivos || {},
      minutosTotales: raw.minutosTotales || {},
      strikes: raw.strikes || {},
      entradasTotales: Number(raw.entradasTotales) || 0,
      salidasTotales: Number(raw.salidasTotales) || 0
    };
  } catch {
    guardarDatos(DEFAULT_DATA);
    return structuredClone(DEFAULT_DATA);
  }
}

function guardarDatos(data) {
  try {
    fs.writeFileSync(TEMP_FILE, JSON.stringify(data, null, 2), 'utf8');
    fs.renameSync(TEMP_FILE, DATA_FILE);
  } catch (err) {
    console.error('❌ Error guardando data.json:', err);
  }
}

function formatearMinutos(totalMins) {
  const mins = Math.max(0, Math.floor(Number(totalMins) || 0));
  const horas = Math.floor(mins / 60);
  const resto = mins % 60;
  return horas > 0 ? `${horas}h ${resto}m` : `${resto}m`;
}

const db = cargarDatos();

function actualizarPresenciaTurno() {
  if (!client.user) return;

  const total = Object.keys(db.turnosActivos).length;
  const estado = total > 0 ? `Activos: ${total}` : 'Fuera de turno';
  const texto = `Entraron: ${db.entradasTotales} | Salieron: ${db.salidasTotales} | ${estado}`;

  client.user.setPresence({
    status: 'dnd',
    activities: [{ name: texto, type: ActivityType.Watching }]
  });
}

const ROLES_PLANTILLA = [
  { name: '🎓👑 | Founder', color: '#2ECC71', hoist: true },
  { name: '👑 | Owner', color: '#E74C3C', hoist: true },
  { name: '🎟️ | All Perms', color: '#992D22', hoist: true },
  { name: '💂‍♂️ | Maxima Seguridad', color: '#1F8B4C', hoist: true },
  { name: '👾 | Bot Oficial', color: '#9B59B6', hoist: true },
  { name: '🤖 | Bot', color: '#2C2F33', hoist: false },
  { name: '🌌 | Head Manager', color: '#1ABC9C', hoist: true },
  { name: '👣 | Manager', color: '#A84300', hoist: true },
  { name: '🧑‍💻 | Developer', color: '#3498DB', hoist: true },
  { name: '| Dev Perms', color: '#95A5A6', hoist: false },
  { name: '👷‍♂️ | Sr Admin', color: '#E91E63', hoist: true },
  { name: '👨‍🏫 | Admin', color: '#E67E22', hoist: true },
  { name: '🕵️‍♂️ | Sr. Mod', color: '#71368A', hoist: true },
  { name: '🙄 | High Staff', color: '#7F8C8D', hoist: true },
  { name: '⭐ | Staff de la semana', color: '#F1C40F', hoist: true },
  { name: '✨ | Soporte de la semana', color: '#2ECC71', hoist: true },
  { name: '👮‍♂️ | Moderador', color: '#2980B9', hoist: true },
  { name: '💂 | Trial Mod', color: '#F39C12', hoist: true },
  { name: '🥷 | Helper', color: '#D35400', hoist: true },
  { name: '⚒️ | Soporte', color: '#27AE60', hoist: true },
  { name: 'Entrevistador', color: '#ECF0F1', hoist: true },
  { name: 'Equipo de Tickets', color: '#BDC3C7', hoist: false },
  { name: 'Equipo de Staff', color: '#95A5A6', hoist: false }
];

const TODOS_LOS_ROLES_STAFF = ROLES_PLANTILLA.map(r => r.name);
const ROLES_QUE_CUENTAN_COMO_STAFF = new Set([
  '🎓👑 | Founder', '👑 | Owner', '🎟️ | All Perms', '💂‍♂️ | Maxima Seguridad',
  '🌌 | Head Manager', '👣 | Manager', '🧑‍💻 | Developer', '| Dev Perms',
  '👷‍♂️ | Sr Admin', '👨‍🏫 | Admin', '🕵️‍♂️ | Sr. Mod', '🙄 | High Staff',
  '⭐ | Staff de la semana', '✨ | Soporte de la semana', '👮‍♂️ | Moderador',
  '💂 | Trial Mod', '🥷 | Helper', '⚒️ | Soporte'
]);

const ESTRUCTURA_CANALES = [
  {
    categoria: '🛡️ LATAM NET | STAFFS',
    canales: [
      { nombre: 'anuncios-staff', tipo: ChannelType.GuildText },
      { nombre: 'chat-staff', tipo: ChannelType.GuildText },
      { nombre: 'turnos-y-strikes', tipo: ChannelType.GuildText },
      { nombre: 'ausencias', tipo: ChannelType.GuildText },
      { nombre: 'Voz Staff 1', tipo: ChannelType.GuildVoice },
      { nombre: 'Voz Staff 2', tipo: ChannelType.GuildVoice },
      { nombre: 'Escenario Staff', tipo: ChannelType.GuildStageVoice }
    ]
  },
  {
    categoria: '🎫 TICKETS Y ENTREVISTAS',
    canales: [
      { nombre: 'tickets-staff', tipo: ChannelType.GuildText },
      { nombre: 'entrevistas-chat', tipo: ChannelType.GuildText },
      { nombre: 'Sala de Entrevistas', tipo: ChannelType.GuildVoice },
      { nombre: 'Escenario Reuniones', tipo: ChannelType.GuildStageVoice }
    ]
  }
];

function construirPermisosPrivados(guild) {
  const overwrites = [
    {
      id: guild.roles.everyone.id,
      deny: [
        PermissionFlagsBits.ViewChannel,
        PermissionFlagsBits.ReadMessageHistory,
        PermissionFlagsBits.Connect
      ]
    }
  ];

  for (const nombreRol of TODOS_LOS_ROLES_STAFF) {
    const rol = guild.roles.cache.find(r => r.name === nombreRol);
    if (!rol) continue;

    overwrites.push({
      id: rol.id,
      allow: [
        PermissionFlagsBits.ViewChannel,
        PermissionFlagsBits.SendMessages,
        PermissionFlagsBits.ReadMessageHistory,
        PermissionFlagsBits.Connect,
        PermissionFlagsBits.Speak
      ]
    });
  }

  if (guild.members.me) {
    overwrites.push({
      id: guild.members.me.id,
      allow: [
        PermissionFlagsBits.ViewChannel,
        PermissionFlagsBits.ManageChannels,
        PermissionFlagsBits.SendMessages,
        PermissionFlagsBits.Connect,
        PermissionFlagsBits.Speak
      ]
    });
  }

  return overwrites;
}

const commands = [
  new SlashCommandBuilder().setName('crear-plantilla').setDescription('Crea roles y canales privados de Latam Net | Staffs').setDefaultMemberPermissions(PermissionFlagsBits.Administrator),
  new SlashCommandBuilder().setName('turno').setDescription('Abre el panel de control de turnos para el Staff de Latam Net'),
  new SlashCommandBuilder().setName('stats-staff').setDescription('Consulta tiempo acumulado y strikes de un staff').addUserOption(o => o.setName('usuario').setDescription('Usuario').setRequired(false)),
  new SlashCommandBuilder().setName('strike').setDescription('Registra un strike interno').setDefaultMemberPermissions(PermissionFlagsBits.Administrator),
  new SlashCommandBuilder().setName('quitar-strike').setDescription('Elimina strikes de un staff').setDefaultMemberPermissions(PermissionFlagsBits.Administrator).addUserOption(o => o.setName('usuario').setDescription('Usuario').setRequired(true)).addBooleanOption(o => o.setName('todos').setDescription('Borrar todos').setRequired(false)),
  new SlashCommandBuilder().setName('ausencia').setDescription('Registra una ausencia temporal del staff'),
  new SlashCommandBuilder().setName('reunion').setDescription('Convoca a reunión de Staff').setDefaultMemberPermissions(PermissionFlagsBits.ManageMessages).addStringOption(o => o.setName('tema').setDescription('Tema').setRequired(true)).addStringOption(o => o.setName('horario').setDescription('Horario').setRequired(true)),
  new SlashCommandBuilder().setName('dar-rol').setDescription('Asigna un rol de la plantilla').setDefaultMemberPermissions(PermissionFlagsBits.ManageRoles).addUserOption(o => o.setName('usuario').setDescription('Usuario').setRequired(true)).addRoleOption(o => o.setName('rol').setDescription('Rol').setRequired(true)),
  new SlashCommandBuilder().setName('borrar-todo').setDescription('⚠️ Borra canales y roles editables (solo OWNER_ID)').setDefaultMemberPermissions(PermissionFlagsBits.Administrator)
].map(c => c.toJSON());
client.once('ready', async () => {
  console.log(`✅ Bot conectado como ${client.user.tag}`);
  actualizarPresenciaTurno();

  const rest = new REST({ version: '10' }).setToken(process.env.TOKEN);
  try {
    await rest.put(Routes.applicationGuildCommands(client.user.id, process.env.GUILD_ID), { body: commands });
    console.log('✅ Comandos registrados correctamente.');	
  } catch (err) {
    console.error('❌ Error registrando comandos:', err);
  }
});

client.on('interactionCreate', async interaction => {
  try {
    if (!interaction.guild) return;

    if (interaction.isChatInputCommand()) {
      const { commandName } = interaction;

      if (commandName === 'crear-plantilla') {
        const botMember = interaction.guild.members.me;
        if (!botMember.permissions.has(PermissionFlagsBits.ManageRoles) || !botMember.permissions.has(PermissionFlagsBits.ManageChannels)) {
          return interaction.reply({ content: '❌ Necesito Gestionar Roles y Gestionar Canales.', ephemeral: true });
        }

        await interaction.reply({ content: '⏳ Creando roles y canales privados para **Latam Net | Staffs**...', ephemeral: true });

        let rolesCreados = 0, rolesOmitidos = 0, canalesCreados = 0, errores = 0;

        for (const rolData of [...ROLES_PLANTILLA].reverse()) {
          if (interaction.guild.roles.cache.find(r => r.name === rolData.name)) {
            rolesOmitidos++;
            continue;
          }
          try {
            await interaction.guild.roles.create({ name: rolData.name, color: rolData.color, hoist: rolData.hoist });
            rolesCreados++;
          } catch (err) {
            errores++;
            console.error(`❌ No se pudo crear el rol ${rolData.name}:`, err);
          }
          await sleep(250);
        }

        for (const bloque of ESTRUCTURA_CANALES) {
          const permisos = construirPermisosPrivados(interaction.guild);
          let categoria = interaction.guild.channels.cache.find(c => c.type === ChannelType.GuildCategory && c.name === bloque.categoria);
          if (!categoria) {
            try {
              categoria = await interaction.guild.channels.create({ name: bloque.categoria, type: ChannelType.GuildCategory, permissionOverwrites: permisos });
              canalesCreados++;
              await sleep(250);
            } catch (err) {
              errores++;
              console.error(`❌ No se pudo crear la categoría ${bloque.categoria}:`, err);
              continue;
            }
          }
          for (const ch of bloque.canales) {
            if (interaction.guild.channels.cache.find(c => c.parentId === categoria.id && c.name === ch.nombre)) continue;
            try {
              await interaction.guild.channels.create({ name: ch.nombre, type: ch.tipo, parent: categoria.id, permissionOverwrites: permisos });
              canalesCreados++;
            } catch (err) {
              errores++;
              console.error(`❌ No se pudo crear el canal ${ch.nombre}:`, err);
            }
            await sleep(250);
          }
        }

        return interaction.followUp({
          content: `✅ Proceso terminado. Roles creados: **${rolesCreados}** (ya existentes: **${rolesOmitidos}**) | Canales/categorías: **${canalesCreados}** | Errores: **${errores}**`,
          ephemeral: true
        });
      }

      if (commandName === 'turno') {
        const embed = new EmbedBuilder().setTitle('🛡️ Control de Turnos — Latam Net | Staffs').setColor('#E74C3C').setTimestamp();
        const row = new ActionRowBuilder().addComponents(
          new ButtonBuilder().setCustomId('entrar_turno').setLabel('Entrar en Turno').setStyle(ButtonStyle.Success),
          new ButtonBuilder().setCustomId('salir_turno').setLabel('Salir de Turno').setStyle(ButtonStyle.Danger)
        );
        return interaction.reply({ embeds: [embed], components: [row] });
      }

      if (commandName === 'stats-staff') {
        const u = interaction.options.getUser('usuario') || interaction.user;
        const mins = db.minutosTotales[u.id] || 0;
        const st = (db.strikes[u.id] || []).length;
        const activo = Boolean(db.turnosActivos[u.id]);
        const embed = new EmbedBuilder()
          .setTitle(`📊 Expediente — ${u.username}`)
          .setColor('#3498DB')
          .addFields(
            { name: 'Estado', value: activo ? '🟢 En turno' : '⚪ Fuera', inline: true },
            { name: 'Tiempo', value: `**${formatearMinutos(mins)}**`, inline: true },
            { name: 'Strikes', value: `**${st} / 3**`, inline: true }
          );
        return interaction.reply({ embeds: [embed] });
      }

      if (commandName === 'strike') {
        const modal = new ModalBuilder().setCustomId('modal_strike').setTitle('Registrar Strike');
        modal.addComponents(
          new ActionRowBuilder().addComponents(new TextInputBuilder().setCustomId('strike_user_id').setLabel('ID del usuario').setStyle(TextInputStyle.Short).setRequired(true)),
          new ActionRowBuilder().addComponents(new TextInputBuilder().setCustomId('strike_motivo').setLabel('Motivo').setStyle(TextInputStyle.Paragraph).setRequired(true)),
          new ActionRowBuilder().addComponents(new TextInputBuilder().setCustomId('strike_evidencia').setLabel('Evidencia').setStyle(TextInputStyle.Short).setRequired(true))
        );
        return interaction.showModal(modal);
      }

      if (commandName === 'quitar-strike') {
        const u = interaction.options.getUser('usuario');
        const todos = interaction.options.getBoolean('todos') || false;
        const arr = db.strikes[u.id] || [];
        if (!arr.length) return interaction.reply({ content: 'ℹ️ Sin strikes.', ephemeral: true });
        if (todos) delete db.strikes[u.id];
        else { arr.pop(); if (!arr.length) delete db.strikes[u.id]; }
        guardarDatos(db);
        return interaction.reply({ content: `✅ Strikes actualizados para <@${u.id}> (${(db.strikes[u.id] || []).length}/3).` });
      }

      if (commandName === 'ausencia') {
        const modal = new ModalBuilder().setCustomId('modal_ausencia').setTitle('Registrar Ausencia');
        modal.addComponents(
          new ActionRowBuilder().addComponents(new TextInputBuilder().setCustomId('ausencia_duracion').setLabel('Duración').setStyle(TextInputStyle.Short).setRequired(true)),
          new ActionRowBuilder().addComponents(new TextInputBuilder().setCustomId('ausencia_motivo').setLabel('Motivo').setStyle(TextInputStyle.Paragraph).setRequired(true))
        );
        return interaction.showModal(modal);
      }

      if (commandName === 'reunion') {
        const embed = new EmbedBuilder()
          .setTitle('📢 Reunión — Latam Net | Staffs')
          .setColor('#F1C40F')
          .addFields(
            { name: 'Tema', value: interaction.options.getString('tema'), inline: false },
            { name: 'Horario', value: interaction.options.getString('horario'), inline: true },
            { name: 'Convoca', value: `<@${interaction.user.id}>`, inline: true }
          );
        const row = new ActionRowBuilder().addComponents(
          new ButtonBuilder().setCustomId('reunion_si').setLabel('Asistiré').setStyle(ButtonStyle.Success),
          new ButtonBuilder().setCustomId('reunion_talvez').setLabel('Tal vez').setStyle(ButtonStyle.Secondary),
          new ButtonBuilder().setCustomId('reunion_no').setLabel('No podré').setStyle(ButtonStyle.Danger)
        );
        return interaction.reply({ embeds: [embed], components: [row] });
      }

      if (commandName === 'dar-rol') {
        const u = interaction.options.getUser('usuario');
        const rol = interaction.options.getRole('rol');
        const miembro = await interaction.guild.members.fetch(u.id).catch(() => null);
        if (!miembro) return interaction.reply({ content: '❌ Usuario no encontrado.', ephemeral: true });
        if (rol.position >= interaction.guild.members.me.roles.highest.position) {
          return interaction.reply({ content: '❌ Rol por encima del bot.', ephemeral: true });
        }
        await miembro.roles.add(rol);
        return interaction.reply({ content: `✅ Rol ${rol} dado a <@${u.id}>.` });
      }

      if (commandName === 'borrar-todo') {
        if (!esOwnerAutorizado(interaction.user.id)) {
          return interaction.reply({ content: '❌ Solo el OWNER_ID puede usar esto.', ephemeral: true });
        }
        const embed = new EmbedBuilder().setTitle('⚠️ BORRADO TOTAL').setDescription('¿Borrar todos los canales, categorías y roles editables?').setColor('#992D22');
        const row = new ActionRowBuilder().addComponents(
          new ButtonBuilder().setCustomId('confirmar_borrar_todo').setLabel('Sí, borrar todo').setStyle(ButtonStyle.Danger),
          new ButtonBuilder().setCustomId('cancelar_borrar_todo').setLabel('Cancelar').setStyle(ButtonStyle.Secondary)
        );
        return interaction.reply({ embeds: [embed], components: [row], ephemeral: true });
      }
    }

    if (interaction.isButton()) {
      const ahora = Math.floor(Date.now() / 1000);
      const uid = interaction.user.id;

      if (interaction.customId === 'cancelar_borrar_todo') {
        if (!esOwnerAutorizado(uid)) return interaction.reply({ content: '❌ No autorizado.', ephemeral: true });
        return interaction.update({ content: '✅ Cancelado.', embeds: [], components: [] });
      }

      if (interaction.customId === 'confirmar_borrar_todo') {
        if (!esOwnerAutorizado(uid)) return interaction.reply({ content: '❌ No autorizado.', ephemeral: true });
        const botMember = interaction.guild.members.me;
        await interaction.update({ content: '⏳ Borrando...', embeds: [], components: [] });

        const canales = await interaction.guild.channels.fetch().catch(() => interaction.guild.channels.cache);
        for (const [, c] of canales) {
          if (c) await c.delete().catch(() => null);
          await sleep(200);
        }

        const roles = await interaction.guild.roles.fetch().catch(() => interaction.guild.roles.cache);
        for (const [, r] of roles) {
          if (!r || r.id === interaction.guild.roles.everyone.id || r.managed || r.position >= botMember.roles.highest.position) continue;
          await r.delete().catch(() => null);
          await sleep(200);
        }

        const base = await interaction.guild.channels.create({ name: 'general-staff', type: ChannelType.GuildText }).catch(() => null);
        if (base) await base.send('🧹 Servidor limpio. Usa `/crear-plantilla` para armar **Latam Net | Staffs**.').catch(() => null);
        return;
      }

      if (interaction.customId === 'entrar_turno') {
        if (db.turnosActivos[uid]) return interaction.reply({ content: '⚠️ Ya estás en turno.', ephemeral: true });
        db.turnosActivos[uid] = ahora;
        db.entradasTotales = (db.entradasTotales || 0) + 1;
        guardarDatos(db);
        actualizarPresenciaTurno();
        return interaction.reply({ content: `🟢 <@${uid}> entró en turno <t:${ahora}:R>.` });
      }

      if (interaction.customId === 'salir_turno') {
        const inicio = db.turnosActivos[uid];
        if (!inicio) return interaction.reply({ content: '⚠️ No estás en turno.', ephemeral: true });
        delete db.turnosActivos[uid];
        db.salidasTotales = (db.salidasTotales || 0) + 1;
        const mins = Math.max(1, Math.floor((ahora - inicio) / 60));
        db.minutosTotales[uid] = (db.minutosTotales[uid] || 0) + mins;
        guardarDatos(db);
        actualizarPresenciaTurno();
        return interaction.reply({ content: `🔴 <@${uid}> salió — Sesión: **${formatearMinutos(mins)}** | Total: **${formatearMinutos(db.minutosTotales[uid])}**.` });
      }

      if (interaction.customId.startsWith('reunion_')) {
        const map = { reunion_si: 'Asistiré', reunion_talvez: 'Tal vez', reunion_no: 'No podré' };
        return interaction.reply({ content: `📋 <@${uid}> marcó **${map[interaction.customId]}**.`, ephemeral: true });
      }
    }

    if (interaction.isModalSubmit()) {
      if (interaction.customId === 'modal_strike') {
        const targetId = interaction.fields.getTextInputValue('strike_user_id').trim();
        const motivo = interaction.fields.getTextInputValue('strike_motivo').trim();
        const evidencia = interaction.fields.getTextInputValue('strike_evidencia').trim();
        if (!db.strikes[targetId]) db.strikes[targetId] = [];
        db.strikes[targetId].push({ motivo, evidencia, por: interaction.user.id });
        guardarDatos(db);
        const total = db.strikes[targetId].length;
        const embed = new EmbedBuilder()
          .setTitle('⚠️ Strike Registrado')
          .setColor(total >= 3 ? '#992D22' : '#E67E22')
          .addFields(
            { name: 'Usuario', value: `<@${targetId}>`, inline: true },
            { name: 'Strikes', value: `**${total}/3**`, inline: true },
            { name: 'Motivo', value: motivo, inline: false },
            { name: 'Evidencia', value: evidencia, inline: false }
          );
        return interaction.reply({ content: total >= 3 ? '🚨 **LÍMITE 3/3 ALCANZADO.**' : undefined, embeds: [embed] });
      }

      if (interaction.customId === 'modal_ausencia') {
        const duracion = interaction.fields.getTextInputValue('ausencia_duracion').trim();
        const motivo = interaction.fields.getTextInputValue('ausencia_motivo').trim();
        const embed = new EmbedBuilder()
          .setTitle('🗓️ Ausencia')
          .setColor('#9B59B6')
          .addFields(
            { name: 'Staff', value: `<@${interaction.user.id}>`, inline: true },
            { name: 'Duración', value: duracion, inline: true },
            { name: 'Motivo', value: motivo, inline: false }
          );
        return interaction.reply({ embeds: [embed] });
      }
    }
  } catch (err) {
    console.error('❌ Error:', err);
  }
});

client.on('guildMemberAdd', async member => {
  if (member.guild.id !== process.env.GUILD_ID.trim()) return;

  let title = '⚠️ Nuevo ingreso al equipo de staff: verificación pendiente';
  let rankText = 'No se pudo consultar su rango en Latam Net El Principal.';
  let statusText = 'Verificación pendiente; revisa que el bot esté en ambos servidores y tenga Server Members Intent.';
  let color = '#F1C40F';

  try {
    const mainGuild = await client.guilds.fetch(MAIN_GUILD_ID);
    const mainMember = await mainGuild.members.fetch(member.id).catch(err => {
      if (err.code === 10007 || err.code === 10013) return null;
      throw err;
    });

    if (!mainMember) {
      title = '🚨 Entró un intruso al equipo de staff';
      rankText = 'No pertenece a Latam Net El Principal.';
      statusText = '🚨 Intruso: no aparece como miembro del servidor principal.';
      color = '#ED4245';
    } else {
      const staffRoles = mainMember.roles.cache
        .filter(role => role.id !== mainGuild.id)
        .filter(role => ROLES_QUE_CUENTAN_COMO_STAFF.has(role.name))
        .sort((a, b) => b.position - a.position);
      const highestStaffRole = staffRoles.first();
      const staffPermissions = [
        PermissionFlagsBits.Administrator,
        PermissionFlagsBits.ManageGuild,
        PermissionFlagsBits.ManageRoles,
        PermissionFlagsBits.ManageChannels,
        PermissionFlagsBits.ManageMessages,
        PermissionFlagsBits.KickMembers,
        PermissionFlagsBits.BanMembers,
        PermissionFlagsBits.ModerateMembers
      ];
      const elevated = staffPermissions.some(permission => mainMember.permissions.has(permission));

      if (highestStaffRole || elevated) {
        title = '👋 Entró un miembro de staff';
        rankText = highestStaffRole ? highestStaffRole.name : 'Staff detectado por permisos del servidor';
        statusText = '✅ Tiene rango o permisos de staff en Latam Net El Principal.';
        color = '#57F287';
      } else {
        title = '🚨 Entró un intruso al equipo de staff';
        const otherRoles = mainMember.roles.cache
          .filter(role => role.id !== mainGuild.id)
          .sort((a, b) => b.position - a.position);
        rankText = otherRoles.first()?.name || 'Sin rango asignado';
        statusText = '🚨 No tiene un rango ni permisos de staff detectables en el servidor principal.';
        color = '#ED4245';
      }
    }
  } catch (err) {
    console.error('❌ No se pudo verificar al nuevo miembro en el servidor principal:', err);
  }

  try {
    const recipient = await client.users.fetch(STAFF_ALERT_USER_ID);
    const embed = new EmbedBuilder()
      .setTitle(title)
      .setColor(color)
      .setDescription(`**Usuario:** ${member.user.tag} (<@${member.id}>)\n**ID:** ${member.id}\n**Servidor:** ${member.guild.name}\n**Rango en Latam Net El Principal:** ${rankText}\n**Estado:** ${statusText}`)
      .setThumbnail(member.user.displayAvatarURL())
      .setTimestamp();
    await recipient.send({ embeds: [embed] });
    console.log(`✅ Aviso de ingreso enviado por DM para ${member.user.tag} (${member.id}).`);
  } catch (err) {
    console.error(`❌ No se pudo enviar DM al destinatario ${STAFF_ALERT_USER_ID}:`, err);
  }
});

client.on('error', err => console.error('❌ Error del cliente Discord:', err));

client.login(process.env.TOKEN).catch(err => {
  console.error('❌ No se pudo iniciar sesión en Discord. Revisa TOKEN y la conectividad.', err);
  process.exitCode = 1;
});

