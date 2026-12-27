# Latam Net Staff Bot (Discord.js)

Standalone staff-team bot, kept separate from the existing Python Latam Bot so its deployment and token are not replaced.

## Join verification

When a member joins the configured staff server (`GUILD_ID`), this bot checks their membership and roles in Latam Net El Principal (`MAIN_GUILD_ID`). It DMs `STAFF_ALERT_USER_ID`: recognized staff receive a staff notice and their highest matching staff rank. Generic membership roles (such as Equipo de Staff, Equipo de Tickets, and Entrevistador) do not count as a staff rank; members without staff ranks/permissions, or not present in the main server, are marked as intruders.

Default IDs: staff guild `1584298986142179350`; main guild `1556031497495122050`; DM recipient `1326657614464946280`.

## Setup

Set these environment variables in the hosting service (never commit a real token):

- `TOKEN`: Discord bot token.
- `GUILD_ID`: staff server ID; defaults are not inserted into existing configuration.
- `OWNER_ID`: authorized owner ID used by the existing bot.
- `MAIN_GUILD_ID`: optional; defaults to `1556031497495122050`.
- `STAFF_ALERT_USER_ID`: optional; defaults to `1326657614464946280`.

Invite this bot to both servers, enable the privileged **Server Members Intent** in Discord Developer Portal, allow the bot to view member lists in both servers, and allow the recipient to receive DMs. Configure `GUILD_ID=1584298986142179350`.

Install with `npm install` and start with `npm start`.
