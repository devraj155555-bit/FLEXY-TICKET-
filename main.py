import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import datetime
import re
import asyncio
import io

# Load config from config.json
CONFIG_PATH = 'config.json'
if not os.path.exists(CONFIG_PATH):
    print('config.json not found. Please create it.')
    exit(1)

with open(CONFIG_PATH, 'r') as f:
    config_data = json.load(f)

# Helper to get config values with type conversion
def get_config(key, default=None, is_int=False):
    val = config_data.get(key, default)
    if is_int and val:
        try: return int(val)
        except: return val
    return val

BOT_TOKEN = os.environ.get('TICKET_BOT_TOKEN') or get_config('BOT_TOKEN')
CLIENT_ID = get_config('CLIENT_ID')
GUILD_ID = get_config('GUILD_ID', is_int=True)
STAFF_ROLE_ID = get_config('STAFF_ROLE_ID', is_int=True)
TICKET_CATEGORY_ID_SUPPORT = get_config('TICKET_CATEGORY_ID_SUPPORT', is_int=True)
TICKET_CATEGORY_ID_CLAIM = get_config('TICKET_CATEGORY_ID_CLAIM', is_int=True)
TICKET_CATEGORY_ID_REPORT = get_config('TICKET_CATEGORY_ID_REPORT', is_int=True)
TICKET_CATEGORY_ID_BUY = get_config('TICKET_CATEGORY_ID_BUY', is_int=True) or TICKET_CATEGORY_ID_SUPPORT
TRANSCRIPT_CHANNEL_ID = get_config('TRANSCRIPT_CHANNEL_ID', is_int=True)
HELPMENU_TITLE = get_config('HELPMENU_TITLE')
PREFIX = get_config('PREFIX', '.')
BRAND_NAME = get_config('BRAND_NAME', 'POLYGON MART')
PANEL_TITLE = get_config('PANEL_TITLE', 'POLYGON MART TICKETS')
PANEL_FOOTER = get_config('PANEL_FOOTER', 'POLYGON MART Ticket System')
HELP_FOOTER = get_config('HELP_FOOTER', 'Warden Ticket System')
DM_FOOTER = get_config('DM_FOOTER', 'Warden Support')

# Helper: parse custom emoji string
def parse_emoji(emoji_string):
    if not emoji_string:
        return None
    emoji_string = emoji_string.strip()
    # match <a:name:id> or <:name:id>
    custom_match = re.match(r'^<(a)?:([\w-]+):(\d+)>$', emoji_string)
    if custom_match:
        return {'id': int(custom_match.group(3)), 'name': custom_match.group(2), 'animated': bool(custom_match.group(1))}
    # fallback: plain/unicode emoji
    return {'unicode': emoji_string}

EMOJI = {
    'SUPPORT': parse_emoji(get_config('EMOJI_SUPPORT')),
    'CLAIM': parse_emoji(get_config('EMOJI_CLAIM')),
    'UNCLAIM': parse_emoji(get_config('EMOJI_UNCLAIM')),
    'CLOSE': parse_emoji(get_config('EMOJI_CLOSE')),
    'BLOCK': parse_emoji(get_config('EMOJI_BLOCK')),
    'ADD': parse_emoji(get_config('EMOJI_ADD')),
    'REMOVE': parse_emoji(get_config('EMOJI_REMOVE')),
    'REPORT': parse_emoji(get_config('EMOJI_REPORT')) or parse_emoji(get_config('EMOJI_BLOCK')),
    'WELCOME': parse_emoji(get_config('EMOJI_WELCOME')),
    'GIVEAWAY': parse_emoji(get_config('EMOJI_GIVEAWAY')),
    'SPARKLES': parse_emoji(get_config('EMOJI_SPARKLES')),
    'BUY': parse_emoji(get_config('EMOJI_BUY', '🛒'))
}

BLOCKED_FILE = 'blocked_users.json'
TICKETS_FILE = 'tickets_data.json'
FOOTERS_FILE = 'guild_footers.json'
COUNTER_FILE = 'ticket_counter.json'
GUILD_SETTINGS_FILE = 'guild_settings.json'
blocked_users = {}
tickets_data = {}
guild_footers = {}
ticket_counters = {}
guild_settings = {}

def load_ticket_counters():
    global ticket_counters
    try:
        if os.path.exists(COUNTER_FILE):
            with open(COUNTER_FILE, 'r') as f:
                ticket_counters = json.load(f) or {}
        else:
            ticket_counters = {}
    except Exception as e:
        print(f'Failed reading counter file: {e}')
        ticket_counters = {}

def save_ticket_counters():
    try:
        with open(COUNTER_FILE, 'w') as f:
            json.dump(ticket_counters, f, indent=2)
    except Exception as e:
        print(f'Failed saving counter file: {e}')

def get_next_ticket_number(guild_id):
    guild_id = str(guild_id)
    ticket_counters[guild_id] = ticket_counters.get(guild_id, 0) + 1
    save_ticket_counters()
    return str(ticket_counters[guild_id]).zfill(3)

def load_guild_footers():
    global guild_footers
    try:
        if os.path.exists(FOOTERS_FILE):
            with open(FOOTERS_FILE, 'r') as f:
                guild_footers = json.load(f) or {}
        else:
            guild_footers = {}
    except Exception as e:
        print(f'Failed reading footers file: {e}')
        guild_footers = {}

def save_guild_footers():
    try:
        with open(FOOTERS_FILE, 'w') as f:
            json.dump(guild_footers, f, indent=2)
    except Exception as e:
        print(f'Failed saving footers file: {e}')

def get_guild_footer(guild, suffix="Ticket System"):
    if guild:
        stored = guild_footers.get(str(guild.id))
        if stored:
            return stored
        gs = guild_settings.get(str(guild.id), {})
        if gs.get('PANEL_FOOTER'):
            return gs['PANEL_FOOTER']
        return f"{guild.name} {suffix}"
    return PANEL_FOOTER

def load_guild_settings():
    global guild_settings
    try:
        if os.path.exists(GUILD_SETTINGS_FILE):
            with open(GUILD_SETTINGS_FILE, 'r') as f:
                guild_settings = json.load(f) or {}
        else:
            guild_settings = {}
    except Exception as e:
        print(f'Failed reading guild settings file: {e}')
        guild_settings = {}

def save_guild_settings():
    try:
        with open(GUILD_SETTINGS_FILE, 'w') as f:
            json.dump(guild_settings, f, indent=2)
    except Exception as e:
        print(f'Failed saving guild settings file: {e}')

def get_guild_setting(guild, key, default=None):
    if guild:
        gs = guild_settings.get(str(guild.id), {})
        val = gs.get(key)
        if val:
            return val
    return default

def load_tickets_data():
    global tickets_data
    try:
        if os.path.exists(TICKETS_FILE):
            with open(TICKETS_FILE, 'r') as f:
                tickets_data = json.load(f) or {}
        else:
            tickets_data = {}
            save_tickets_data()
    except Exception as e:
        print(f'Failed reading tickets file: {e}')
        tickets_data = {}

def save_tickets_data():
    try:
        with open(TICKETS_FILE, 'w') as f:
            json.dump(tickets_data, f, indent=2)
    except Exception as e:
        print(f'Failed saving tickets file: {e}')

def add_ticket(channel_id, data):
    tickets_data[str(channel_id)] = data
    save_tickets_data()

def remove_ticket(channel_id):
    channel_id = str(channel_id)
    if channel_id in tickets_data:
        del tickets_data[channel_id]
        save_tickets_data()

def get_ticket(channel_id):
    return tickets_data.get(str(channel_id))

def load_blocked_users():
    global blocked_users
    try:
        if os.path.exists(BLOCKED_FILE):
            with open(BLOCKED_FILE, 'r') as f:
                blocked_users = json.load(f) or {}
        else:
            blocked_users = {}
            save_blocked_users()
        
        now = datetime.datetime.now().timestamp() * 1000
        dirty = False
        to_delete = []
        for uid, entry in blocked_users.items():
            if now >= entry['expires']:
                to_delete.append(uid)
                dirty = True
        for uid in to_delete:
            del blocked_users[uid]
        if dirty:
            save_blocked_users()
    except Exception as e:
        print(f'Failed reading blocked file: {e}')
        blocked_users = {}

def save_blocked_users():
    try:
        with open(BLOCKED_FILE, 'w') as f:
            json.dump(blocked_users, f, indent=2)
    except Exception as e:
        print(f'Failed saving blocked file: {e}')

def is_user_blocked(user_id):
    user_id = str(user_id)
    entry = blocked_users.get(user_id)
    if not entry:
        return False
    if datetime.datetime.now().timestamp() * 1000 >= entry['expires']:
        del blocked_users[user_id]
        save_blocked_users()
        return False
    return True

class MyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(command_prefix=PREFIX, intents=intents, help_command=None)

    async def setup_hook(self):
        load_blocked_users()
        load_tickets_data()
        load_guild_footers()
        load_ticket_counters()
        load_guild_settings()
        
        self.add_view(PanelView())
        self.add_view(TicketControls(is_claimed=False))
        self.add_view(TicketControls(is_claimed=True))
        
        print(f"Registered persistent views. Loaded {len(tickets_data)} active tickets.")
        
        try:
            await self.tree.sync()
            print("Synced commands globally")
        except discord.Forbidden:
            print("Warning: Could not sync commands. Missing 'applications.commands' scope or permission.")
        except Exception as e:
            print(f"Error syncing commands: {e}")

bot = MyBot()

def get_emoji_str(key):
    e = EMOJI.get(key)
    if not e: return None
    if 'unicode' in e: return e['unicode']
    return f"<{ 'a' if e['animated'] else '' }:{e['name']}:{e['id']}>"

class TicketControls(discord.ui.View):
    def __init__(self, is_claimed=False):
        super().__init__(timeout=None)
        self.add_buttons(is_claimed)

    def add_buttons(self, is_claimed):
        self.clear_items()
        if not is_claimed:
            claim_btn = discord.ui.Button(label="Claim", style=discord.ButtonStyle.success, custom_id="action_claim")
            e = EMOJI['CLAIM']
            if e: claim_btn.emoji = discord.PartialEmoji(name=e.get('name'), id=e.get('id'), animated=e.get('animated')) if 'id' in e else e.get('unicode')
            claim_btn.callback = self.claim_callback
            self.add_item(claim_btn)
        else:
            unclaim_btn = discord.ui.Button(label="Unclaim", style=discord.ButtonStyle.secondary, custom_id="action_unclaim")
            e = EMOJI['UNCLAIM']
            if e: unclaim_btn.emoji = discord.PartialEmoji(name=e.get('name'), id=e.get('id'), animated=e.get('animated')) if 'id' in e else e.get('unicode')
            unclaim_btn.callback = self.unclaim_callback
            self.add_item(unclaim_btn)

        add_btn = discord.ui.Button(label="Add User", style=discord.ButtonStyle.secondary, custom_id="action_add")
        e = EMOJI['ADD']
        if e: add_btn.emoji = discord.PartialEmoji(name=e.get('name'), id=e.get('id'), animated=e.get('animated')) if 'id' in e else e.get('unicode')
        add_btn.callback = self.add_user_callback
        self.add_item(add_btn)

        remove_btn = discord.ui.Button(label="Remove User", style=discord.ButtonStyle.secondary, custom_id="action_remove")
        e = EMOJI['REMOVE']
        if e: remove_btn.emoji = discord.PartialEmoji(name=e.get('name'), id=e.get('id'), animated=e.get('animated')) if 'id' in e else e.get('unicode')
        remove_btn.callback = self.remove_user_callback
        self.add_item(remove_btn)

        close_btn = discord.ui.Button(label="Close", style=discord.ButtonStyle.danger, custom_id="action_close")
        e = EMOJI['CLOSE']
        if e: close_btn.emoji = discord.PartialEmoji(name=e.get('name'), id=e.get('id'), animated=e.get('animated')) if 'id' in e else e.get('unicode')
        close_btn.callback = self.close_callback
        self.add_item(close_btn)

    async def claim_callback(self, interaction: discord.Interaction):
        if not any(role.id == STAFF_ROLE_ID for role in interaction.user.roles):
            return await interaction.response.send_message("Only staff can claim tickets.", ephemeral=True)
        if "Claimed by:" in (interaction.channel.topic or ""):
            return await interaction.response.send_message("Already claimed.", ephemeral=True)
        
        new_topic = f"{interaction.channel.topic or ''} | Claimed by: {interaction.user.name}"
        await interaction.channel.edit(topic=new_topic)
        
        embed = discord.Embed(color=discord.Color.green(), description=f"{get_emoji_str('CLAIM') or ''} {interaction.user.mention} has claimed this ticket.")
        await interaction.channel.send(embed=embed)
        
        # Update view
        self.add_buttons(is_claimed=True)
        await interaction.response.edit_message(view=self)

    async def unclaim_callback(self, interaction: discord.Interaction):
        if not any(role.id == STAFF_ROLE_ID for role in interaction.user.roles):
            return await interaction.response.send_message("Only staff can unclaim tickets.", ephemeral=True)
        
        topic = interaction.channel.topic or ""
        if " | Claimed by:" in topic:
            new_topic = topic.split(" | Claimed by:")[0]
            await interaction.channel.edit(topic=new_topic)
        
        embed = discord.Embed(color=discord.Color.secondary(), description=f"{interaction.user.mention} has unclaimed this ticket.")
        await interaction.channel.send(embed=embed)
        
        self.add_buttons(is_claimed=False)
        await interaction.response.edit_message(view=self)

    async def add_user_callback(self, interaction: discord.Interaction):
        if not any(role.id == STAFF_ROLE_ID for role in interaction.user.roles):
            return await interaction.response.send_message("Only staff can do this.", ephemeral=True)
        await interaction.response.send_modal(AddRemoveUserModal(action="add"))

    async def remove_user_callback(self, interaction: discord.Interaction):
        if not any(role.id == STAFF_ROLE_ID for role in interaction.user.roles):
            return await interaction.response.send_message("Only staff can do this.", ephemeral=True)
        await interaction.response.send_modal(AddRemoveUserModal(action="remove"))

    async def close_callback(self, interaction: discord.Interaction):
        is_staff = any(role.id == STAFF_ROLE_ID for role in interaction.user.roles) or interaction.user.guild_permissions.administrator
        is_creator = str(interaction.user.id) in (interaction.channel.topic or "")
        if not is_staff and not is_creator:
            return await interaction.response.send_message("Only staff or the ticket creator can close this ticket.", ephemeral=True)
        await close_ticket(interaction, f"Closed via Close button by {interaction.user.name}")

class AddRemoveUserModal(discord.ui.Modal):
    def __init__(self, action):
        super().__init__(title="Add user to ticket" if action == "add" else "Remove user from ticket")
        self.action = action
        self.user_input = discord.ui.TextInput(label="User mention or ID", placeholder="e.g. @User or 123456789012345678", required=True)
        self.add_item(self.user_input)

    async def on_submit(self, interaction: discord.Interaction):
        val = self.user_input.value.strip()
        user_id = None
        if val.startswith('<@') and val.endswith('>'):
            user_id = int(re.sub(r'\D', '', val))
        elif val.isdigit():
            user_id = int(val)
        
        if not user_id:
            return await interaction.response.send_message("Invalid user ID or mention.", ephemeral=True)
        
        member = interaction.guild.get_member(user_id)
        if not member:
            return await interaction.response.send_message("Could not find that member in the guild.", ephemeral=True)

        if self.action == "add":
            await interaction.channel.set_permissions(member, view_channel=True, send_messages=True)
            await interaction.channel.send(f"➕ **User Added:** {member.mention} (added by {interaction.user.mention})")
            await interaction.response.send_message(f"{member.name} added to ticket.", ephemeral=True)
        else:
            await interaction.channel.set_permissions(member, overwrite=None)
            await interaction.channel.send(f"➖ **User Removed:** {member.mention} (removed by {interaction.user.mention})")
            await interaction.response.send_message(f"{member.name} removed from ticket.", ephemeral=True)

async def generate_transcript(channel):
    transcript_lines = []
    transcript_lines.append(f"{'='*60}")
    transcript_lines.append(f"TRANSCRIPT: {channel.name}")
    transcript_lines.append(f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    transcript_lines.append(f"Topic: {channel.topic or 'N/A'}")
    transcript_lines.append(f"{'='*60}\n")
    
    messages = []
    async for msg in channel.history(limit=500, oldest_first=True):
        messages.append(msg)
    
    for msg in messages:
        timestamp = msg.created_at.strftime('%Y-%m-%d %H:%M:%S')
        author = f"{msg.author.name}"
        
        line = f"[{timestamp}] {author}"
        if msg.author.bot:
            line += " [BOT]"
        line += f": {msg.content}" if msg.content else ":"
        transcript_lines.append(line)
        
        if msg.embeds:
            for embed in msg.embeds:
                if embed.title:
                    transcript_lines.append(f"    [Embed Title]: {embed.title}")
                if embed.description:
                    transcript_lines.append(f"    [Embed]: {embed.description[:200]}...")
        
        if msg.attachments:
            for att in msg.attachments:
                transcript_lines.append(f"    [Attachment]: {att.filename} - {att.url}")
        
        if msg.stickers:
            for sticker in msg.stickers:
                transcript_lines.append(f"    [Sticker]: {sticker.name}")
    
    transcript_lines.append(f"\n{'='*60}")
    transcript_lines.append(f"END OF TRANSCRIPT - {len(messages)} messages")
    transcript_lines.append(f"{'='*60}")
    
    return "\n".join(transcript_lines)

async def close_ticket(interaction, reason):
    channel = interaction.channel
    if not channel or not channel.name.startswith('ticket-'):
        if not interaction.response.is_done():
            await interaction.response.send_message("This must be used inside a ticket channel.", ephemeral=True)
        return

    if not interaction.response.is_done():
        await interaction.response.send_message("Generating transcript and closing ticket...", ephemeral=True)
    else:
        await interaction.followup.send("Generating transcript and closing ticket...", ephemeral=True)

    transcript_text = await generate_transcript(channel)
    transcript_file = io.BytesIO(transcript_text.encode('utf-8'))
    filename = f"transcript-{channel.name}-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}.txt"

    creator = None
    creator_id_match = re.search(r'\((\d+)\)', channel.topic or "")
    if creator_id_match:
        creator_id = int(creator_id_match.group(1))
        creator = interaction.guild.get_member(creator_id) or await bot.fetch_user(creator_id)
        if creator:
            try:
                embed = discord.Embed(title="Ticket Closed", color=discord.Color.orange(), description=f"Your ticket **{channel.name}** has been closed. Thank you for contacting support.\n\nA transcript of your conversation is attached below.")
                transcript_file.seek(0)
                await creator.send(embed=embed, file=discord.File(fp=transcript_file, filename=filename))
            except: pass

    logs = interaction.guild.get_channel(TRANSCRIPT_CHANNEL_ID)
    if logs:
        embed = discord.Embed(
            title="Ticket Closed",
            color=discord.Color.orange(),
            description=f"**Channel:** #{channel.name}\n**Reason:** {reason}\n**Closed by:** {interaction.user.mention}"
        )
        embed.add_field(name="Topic", value=channel.topic or "N/A", inline=False)
        embed.timestamp = datetime.datetime.now()
        
        transcript_file.seek(0)
        await logs.send(embed=embed, file=discord.File(fp=transcript_file, filename=filename))
    
    await asyncio.sleep(2)
    remove_ticket(channel.id)
    await channel.delete()

class PanelView(discord.ui.View):
    def __init__(self, use_emoji=True):
        super().__init__(timeout=None)
        
        support_btn = discord.ui.Button(label="Support", style=discord.ButtonStyle.primary, custom_id="ticket_support")
        if use_emoji:
            e = EMOJI['SUPPORT']
            if e: support_btn.emoji = discord.PartialEmoji(name=e.get('name'), id=e.get('id'), animated=e.get('animated')) if 'id' in e else e.get('unicode')
        support_btn.callback = self.support_callback
        self.add_item(support_btn)

        claim_btn = discord.ui.Button(label="Claim", style=discord.ButtonStyle.success, custom_id="ticket_claim")
        if use_emoji:
            e = EMOJI['CLAIM']
            if e: claim_btn.emoji = discord.PartialEmoji(name=e.get('name'), id=e.get('id'), animated=e.get('animated')) if 'id' in e else e.get('unicode')
        claim_btn.callback = self.claim_callback
        self.add_item(claim_btn)

        report_btn = discord.ui.Button(label="Report", style=discord.ButtonStyle.danger, custom_id="ticket_report")
        if use_emoji:
            e = EMOJI['REPORT']
            if e: report_btn.emoji = discord.PartialEmoji(name=e.get('name'), id=e.get('id'), animated=e.get('animated')) if 'id' in e else e.get('unicode')
        report_btn.callback = self.report_callback
        self.add_item(report_btn)

        buy_btn = discord.ui.Button(label="Buy", style=discord.ButtonStyle.secondary, custom_id="ticket_buy")
        if use_emoji:
            e = EMOJI['BUY']
            if e: buy_btn.emoji = discord.PartialEmoji(name=e.get('name'), id=e.get('id'), animated=e.get('animated')) if 'id' in e else e.get('unicode')
        buy_btn.callback = self.buy_callback
        self.add_item(buy_btn)

    async def create_ticket(self, interaction, type_name):
        if is_user_blocked(interaction.user.id):
            return await interaction.response.send_message("You are blocked from creating tickets.", ephemeral=True)
        
        existing_ticket = next(
            (t for t in tickets_data.values()
             if t.get('creator_id') == interaction.user.id
             and t.get('guild_id') == interaction.guild.id
             and interaction.guild.get_channel(int(t.get('channel_id', 0)))),
            None
        )
        if existing_ticket:
            ch = interaction.guild.get_channel(int(existing_ticket['channel_id']))
            if ch:
                return await interaction.response.send_message(f"You already have an open ticket: {ch.mention}", ephemeral=True)

        ticket_number = get_next_ticket_number(interaction.guild.id)
        channel_name = f"ticket-{ticket_number}"

        category_id = {
            'support': TICKET_CATEGORY_ID_SUPPORT,
            'claim': TICKET_CATEGORY_ID_CLAIM,
            'report': TICKET_CATEGORY_ID_REPORT,
            'buy': TICKET_CATEGORY_ID_BUY
        }.get(type_name, TICKET_CATEGORY_ID_SUPPORT)
        
        category = interaction.guild.get_channel(category_id)
        
        staff_role = interaction.guild.get_role(STAFF_ROLE_ID)

        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(
                view_channel=False,
                read_messages=False,
                send_messages=False
            ),
            interaction.guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                manage_channels=True,
                manage_permissions=True
            ),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True,
                read_messages=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
                embed_links=True
            ),
        }
        
        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(
                view_channel=True,
                read_messages=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
                embed_links=True,
                manage_messages=True
            )

        channel = await interaction.guild.create_text_channel(
            name=channel_name,
            category=category,
            topic=f"{type_name.upper()} | Ticket for: {interaction.user.name} ({interaction.user.id})",
            overwrites=overwrites
        )

        desc = ""
        if type_name == 'report':
            desc = f"{get_emoji_str('REPORT') or ''} **Report Ticket**\n\nPlease provide details and evidence."
        elif type_name == 'claim':
            desc = f"{get_emoji_str('CLAIM') or ''} **Claim Ticket**\n\nAttach proof for verification."
        elif type_name == 'buy':
            desc = f"{get_emoji_str('BUY') or '🛒'} **Buy Ticket**\n\nMention what you want to buy and our team will assist you."
        else:
            desc = f"{get_emoji_str('SUPPORT') or ''} **Support Ticket**\n\nDescribe your issue."

        emoji_key = {
            'support': 'SUPPORT',
            'claim': 'CLAIM',
            'report': 'REPORT',
            'buy': 'BUY'
        }.get(type_name, 'SUPPORT')
        
        ticket_emoji = get_emoji_str(emoji_key) or ''
        claim_emoji = get_emoji_str('CLAIM') or '🎁'

        embed = discord.Embed(
            title=f"{type_name.capitalize()} Ticket", 
            description=f"Welcome {interaction.user.mention}\n\n{desc}\n\n{claim_emoji} **Claim**\nStaff can claim this ticket.", 
            color=discord.Color.blue()
        )
        embed.set_footer(text=get_guild_footer(interaction.guild))

        await channel.send(content=f"<@&{STAFF_ROLE_ID}>, {interaction.user.mention} opened a ticket.", embed=embed, view=TicketControls())
        
        add_ticket(channel.id, {
            'channel_id': channel.id,
            'channel_name': channel.name,
            'type': type_name,
            'creator_id': interaction.user.id,
            'creator_name': interaction.user.name,
            'guild_id': interaction.guild.id,
            'created_at': datetime.datetime.now().isoformat(),
            'claimed': False
        })
        
        await interaction.response.send_message(f"Ticket created: {channel.mention}", ephemeral=True)

    async def support_callback(self, interaction): await self.create_ticket(interaction, "support")
    async def claim_callback(self, interaction): await self.create_ticket(interaction, "claim")
    async def report_callback(self, interaction): await self.create_ticket(interaction, "report")
    async def buy_callback(self, interaction): await self.create_ticket(interaction, "buy")

@bot.tree.command(name="help", description="Show help menu")
async def help_command(interaction: discord.Interaction):
    guild_helpmenu_title = get_guild_setting(interaction.guild, 'HELPMENU_TITLE', HELPMENU_TITLE) or 'Tickets Help'
    embed = discord.Embed(color=0x0099FF, title=guild_helpmenu_title)

    embed.add_field(name='━━━━ 🛡️ Admin Commands ━━━━', value='\u200b', inline=False)
    embed.add_field(name='/panel [channel]', value='Create the ticket panel', inline=True)
    embed.add_field(name='/setticket <type> <category>', value='Set ticket category', inline=True)
    embed.add_field(name='/addstaff <role>', value='Set the staff role', inline=True)
    embed.add_field(name='/setup', value='Customize server branding', inline=True)
    embed.add_field(name='/setpanel', value='Set custom panel description', inline=True)
    embed.add_field(name='/setfooter <name>', value='Set custom footer name', inline=True)
    embed.add_field(name='/setstatus <type> <text>', value='Change bot status', inline=True)
    embed.add_field(name='/role <user> <role>', value='Give/remove role from user', inline=True)
    embed.add_field(name='/emoji', value='Import emojis to server', inline=True)

    embed.add_field(name='━━━━ 🎫 Ticket Commands ━━━━', value='\u200b', inline=False)
    embed.add_field(name='/close', value='Close current ticket', inline=True)
    embed.add_field(name='/rename <name>', value='Rename current ticket', inline=True)
    embed.add_field(name='/ticket_add <user>', value='Add a user to ticket', inline=True)
    embed.add_field(name='/ticket_remove <user>', value='Remove a user from ticket', inline=True)
    embed.add_field(name='/block <user> <duration> [reason]', value='Block user from tickets\n`30m` `2h` `1d` `1w` `permanent`', inline=True)
    embed.add_field(name='/unblock <user>', value='Unblock a user immediately', inline=True)

    embed.add_field(name='━━━━ 🌐 General Commands ━━━━', value='\u200b', inline=False)
    embed.add_field(name='/help', value='Show this help menu', inline=True)
    embed.add_field(name='/invite', value='Get bot invite link', inline=True)

    guild_help_footer = get_guild_setting(interaction.guild, 'HELP_FOOTER', HELP_FOOTER)
    embed.set_footer(text=guild_help_footer)
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="invite", description="Get the invite link to add this bot to your server")
async def invite_command(interaction: discord.Interaction):
    invite_url = f"https://discord.com/oauth2/authorize?client_id={CLIENT_ID}&permissions=8&scope=bot%20applications.commands"
    footer = get_guild_footer(interaction.guild)
    embed = discord.Embed(
        title="🔗 Invite Bot",
        description=f"Click the link below to add this bot to your server!\n\n[**Click here to invite**]({invite_url})",
        color=0x5865F2
    )
    embed.set_footer(text=footer)
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="setstatus", description="Change the bot's status")
@app_commands.describe(status_type="Type: playing/watching/listening/streaming/competing", text="Status text to display")
@app_commands.checks.has_permissions(administrator=True)
async def setstatus_command(interaction: discord.Interaction, status_type: str, text: str):
    status_type = status_type.lower()
    activity_map = {
        "playing": discord.ActivityType.playing,
        "watching": discord.ActivityType.watching,
        "listening": discord.ActivityType.listening,
        "streaming": discord.ActivityType.streaming,
        "competing": discord.ActivityType.competing
    }
    if status_type not in activity_map:
        return await interaction.response.send_message(
            "❌ Invalid type! Use: `playing`, `watching`, `listening`, `streaming`, or `competing`",
            ephemeral=True
        )
    activity = discord.Activity(type=activity_map[status_type], name=text)
    await bot.change_presence(activity=activity)
    footer = get_guild_footer(interaction.guild)
    embed = discord.Embed(
        title="✅ Status Updated",
        description=f"**Type:** {status_type.capitalize()}\n**Text:** {text}",
        color=0x2ECC71
    )
    embed.set_footer(text=footer)
    await interaction.response.send_message(embed=embed, ephemeral=True)

class SetupModal(discord.ui.Modal, title="Server Setup - FLEXY TICKET"):
    panel_title = discord.ui.TextInput(
        label="Panel Title",
        placeholder="e.g. MY SERVER TICKETS",
        default="",
        required=False,
        max_length=100
    )
    panel_footer = discord.ui.TextInput(
        label="Panel Footer",
        placeholder="e.g. MY SERVER Ticket System",
        default="",
        required=False,
        max_length=100
    )
    help_footer = discord.ui.TextInput(
        label="Help Menu Footer",
        placeholder="e.g. MY SERVER HELP MENU",
        default="",
        required=False,
        max_length=100
    )
    dm_footer = discord.ui.TextInput(
        label="DM Footer",
        placeholder="e.g. MY SERVER SUPPORT",
        default="",
        required=False,
        max_length=100
    )
    helpmenu_title = discord.ui.TextInput(
        label="Help Menu Title",
        placeholder="e.g. 🌪️ MY SERVER HELP MENU",
        default="",
        required=False,
        max_length=100
    )

    async def on_submit(self, interaction: discord.Interaction):
        gid = str(interaction.guild.id)
        if gid not in guild_settings:
            guild_settings[gid] = {}
        if self.panel_title.value:
            guild_settings[gid]['PANEL_TITLE'] = self.panel_title.value
        if self.panel_footer.value:
            guild_settings[gid]['PANEL_FOOTER'] = self.panel_footer.value
            guild_footers[gid] = self.panel_footer.value
            save_guild_footers()
        if self.help_footer.value:
            guild_settings[gid]['HELP_FOOTER'] = self.help_footer.value
        if self.dm_footer.value:
            guild_settings[gid]['DM_FOOTER'] = self.dm_footer.value
        if self.helpmenu_title.value:
            guild_settings[gid]['HELPMENU_TITLE'] = self.helpmenu_title.value
        save_guild_settings()

        gs = guild_settings[gid]
        lines = []
        if gs.get('PANEL_TITLE'): lines.append(f"**Panel Title:** {gs['PANEL_TITLE']}")
        if gs.get('PANEL_FOOTER'): lines.append(f"**Panel Footer:** {gs['PANEL_FOOTER']}")
        if gs.get('HELP_FOOTER'): lines.append(f"**Help Footer:** {gs['HELP_FOOTER']}")
        if gs.get('DM_FOOTER'): lines.append(f"**DM Footer:** {gs['DM_FOOTER']}")
        if gs.get('HELPMENU_TITLE'): lines.append(f"**Help Menu Title:** {gs['HELPMENU_TITLE']}")

        embed = discord.Embed(
            title="✅ Server Setup Saved",
            description="\n".join(lines) if lines else "No changes made.",
            color=0x2ECC71
        )
        embed.set_footer(text=gs.get('PANEL_FOOTER', PANEL_FOOTER))
        await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="setup", description="Setup custom branding for this server (Admin only)")
@app_commands.checks.has_permissions(administrator=True)
async def setup_command(interaction: discord.Interaction):
    gid = str(interaction.guild.id)
    gs = guild_settings.get(gid, {})
    modal = SetupModal()
    if gs.get('PANEL_TITLE'): modal.panel_title.default = gs['PANEL_TITLE']
    if gs.get('PANEL_FOOTER'): modal.panel_footer.default = gs['PANEL_FOOTER']
    if gs.get('HELP_FOOTER'): modal.help_footer.default = gs['HELP_FOOTER']
    if gs.get('DM_FOOTER'): modal.dm_footer.default = gs['DM_FOOTER']
    if gs.get('HELPMENU_TITLE'): modal.helpmenu_title.default = gs['HELPMENU_TITLE']
    await interaction.response.send_modal(modal)

@bot.tree.command(name="setfooter", description="Set a custom footer name for this server")
@app_commands.describe(name="Name to display in the footer")
@app_commands.checks.has_permissions(administrator=True)
async def setfooter_command(interaction: discord.Interaction, name: str):
    guild_footers[str(interaction.guild.id)] = name
    save_guild_footers()
    embed = discord.Embed(
        title="✅ Footer Updated",
        description=f"The footer for this server has been set to **{name}**.\nThis name will appear in all bot footers.",
        color=0x2ECC71
    )
    embed.set_footer(text=name)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="setticket", description="Set the ticket category — select a category where tickets will open")
@app_commands.describe(
    ticket_type="Ticket type: support / claim / report / buy / all",
    category="The category where tickets of this type will be created"
)
@app_commands.choices(ticket_type=[
    app_commands.Choice(name="support", value="support"),
    app_commands.Choice(name="claim",   value="claim"),
    app_commands.Choice(name="report",  value="report"),
    app_commands.Choice(name="buy",     value="buy"),
    app_commands.Choice(name="all",     value="all"),
])
@app_commands.checks.has_permissions(administrator=True)
async def setticket_command(interaction: discord.Interaction, ticket_type: str, category: discord.CategoryChannel):
    global TICKET_CATEGORY_ID_SUPPORT, TICKET_CATEGORY_ID_CLAIM, TICKET_CATEGORY_ID_REPORT, TICKET_CATEGORY_ID_BUY

    cat_id = category.id
    types_to_set = ['support', 'claim', 'report', 'buy'] if ticket_type == 'all' else [ticket_type]

    for t in types_to_set:
        config_key = f"TICKET_CATEGORY_ID_{t.upper()}"
        config_data[config_key] = str(cat_id)
        if t == 'support': TICKET_CATEGORY_ID_SUPPORT = cat_id
        elif t == 'claim':   TICKET_CATEGORY_ID_CLAIM   = cat_id
        elif t == 'report':  TICKET_CATEGORY_ID_REPORT  = cat_id
        elif t == 'buy':     TICKET_CATEGORY_ID_BUY     = cat_id

    try:
        with open(CONFIG_PATH, 'w') as f:
            json.dump(config_data, f, indent=2)
    except Exception as e:
        return await interaction.response.send_message(f"❌ Failed to save config: {e}", ephemeral=True)

    type_display = "All ticket types" if ticket_type == 'all' else f"`{ticket_type.capitalize()}`"
    embed = discord.Embed(
        title="✅ Ticket Category Set",
        description=(
            f"{type_display} will now open in the **{category.name}** category."
        ),
        color=0x2ECC71
    )
    embed.set_footer(text=get_guild_footer(interaction.guild))
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="addstaff", description="Set the staff role — this role will have access to all tickets")
@app_commands.describe(role="The role to set as staff")
@app_commands.checks.has_permissions(administrator=True)
async def addstaff_command(interaction: discord.Interaction, role: discord.Role):
    global STAFF_ROLE_ID
    STAFF_ROLE_ID = role.id

    config_data['STAFF_ROLE_ID'] = str(role.id)
    try:
        with open(CONFIG_PATH, 'w') as f:
            json.dump(config_data, f, indent=2)
    except Exception as e:
        return await interaction.response.send_message(f"❌ Failed to save config: {e}", ephemeral=True)

    footer = get_guild_footer(interaction.guild)
    embed = discord.Embed(
        title="✅ Staff Role Set",
        description=f"{role.mention} has been set as the staff role.\nThis role will have access to all tickets and staff permissions.",
        color=0x2ECC71
    )
    embed.set_footer(text=footer)
    await interaction.response.send_message(embed=embed)

def build_panel_description(guild, welcome_emoji, giveaway_emoji, sparkles_emoji):
    custom_desc = get_guild_setting(guild, 'PANEL_DESCRIPTION', None)
    if custom_desc:
        return custom_desc
    lines = [
        f"Welcome to our server! {giveaway_emoji}",
        'We have a ticket system to make sure your requests are handled quickly and efficiently. Please open a ticket using the buttons below that best match your need:',
        '────────────────────────',
        f"{get_emoji_str('SUPPORT') or '🛠️'} **Support** – Facing an issue or need help?",
        f"{get_emoji_str('CLAIM') or '🎁'} **Claim** – Got a reward or role to claim?",
        f"{get_emoji_str('REPORT') or '⚠️'} **Report** – Report scams, abuse, or rule-breakers.",
        f"{get_emoji_str('BUY') or '🛒'} **Buy** – Want to purchase something from our store?",
        '────────────────────────',
        '> Please provide clear information in your ticket so our team can respond quickly.',
        f'Thank you for being part of the community! {sparkles_emoji}'
    ]
    return "\n".join(lines)

class SetPanelModal(discord.ui.Modal, title="Panel Description Setup"):
    description_text = discord.ui.TextInput(
        label="Panel Description",
        style=discord.TextStyle.paragraph,
        placeholder="Write your custom panel description here...",
        required=True,
        max_length=2000
    )

    async def on_submit(self, interaction: discord.Interaction):
        gid = str(interaction.guild.id)
        if gid not in guild_settings:
            guild_settings[gid] = {}
        guild_settings[gid]['PANEL_DESCRIPTION'] = self.description_text.value
        save_guild_settings()
        embed = discord.Embed(
            title="✅ Panel Description Updated",
            description=f"**New description:**\n\n{self.description_text.value}",
            color=0x2ECC71
        )
        embed.set_footer(text=get_guild_footer(interaction.guild))
        await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="setpanel", description="Set custom description for the ticket panel")
@app_commands.checks.has_permissions(administrator=True)
async def setpanel_cmd(interaction: discord.Interaction):
    gid = str(interaction.guild.id)
    gs = guild_settings.get(gid, {})
    modal = SetPanelModal()
    if gs.get('PANEL_DESCRIPTION'):
        modal.description_text.default = gs['PANEL_DESCRIPTION']
    await interaction.response.send_modal(modal)

@bot.tree.command(name="panel", description="Create the ticket panel")
@app_commands.describe(channel="Channel to post panel")
@app_commands.checks.has_permissions(administrator=True)
async def panel_command(interaction: discord.Interaction, channel: discord.TextChannel = None):
    target = channel or interaction.channel
    guild_panel_title = get_guild_setting(interaction.guild, 'PANEL_TITLE', PANEL_TITLE)
    embed = discord.Embed(color=0x3498DB, title=f'{get_emoji_str("WELCOME") or ""} {guild_panel_title}')
    welcome_emoji = get_emoji_str('WELCOME') or '👋'
    giveaway_emoji = get_emoji_str('GIVEAWAY') or '🎉'
    sparkles_emoji = get_emoji_str('SPARKLES') or '✨'
    embed.description = build_panel_description(interaction.guild, welcome_emoji, giveaway_emoji, sparkles_emoji)
    embed.set_footer(text=get_guild_footer(interaction.guild))
    await interaction.response.send_message(f"Panel created in {target.mention}", ephemeral=True)
    try:
        await target.send(embed=embed, view=PanelView(use_emoji=True))
    except discord.HTTPException as e:
        if e.code == 50035:
            await target.send(embed=embed, view=PanelView(use_emoji=False))
        else:
            raise

@bot.tree.command(name="close", description="Close this ticket channel")
async def close_command(interaction: discord.Interaction):
    is_staff = any(role.id == STAFF_ROLE_ID for role in interaction.user.roles) or interaction.user.guild_permissions.administrator
    if not is_staff:
        return await interaction.response.send_message("You must be staff to close tickets.", ephemeral=True)
    await close_ticket(interaction, f"Closed via /close by {interaction.user.name}")

@bot.tree.command(name="ticket_add", description="Add a user to the ticket")
async def ticket_add_cmd(interaction: discord.Interaction, user: discord.Member):
    if not any(role.id == STAFF_ROLE_ID for role in interaction.user.roles) and not interaction.user.guild_permissions.manage_channels:
        return await interaction.response.send_message("You must be staff to do that.", ephemeral=True)
    if not interaction.channel.name.startswith("ticket-"):
        return await interaction.response.send_message("This must be used inside a ticket channel.", ephemeral=True)
    
    await interaction.channel.set_permissions(user, view_channel=True, send_messages=True)
    await interaction.channel.send(f"➕ **User Added:** {user.mention} (added by {interaction.user.mention})")
    await interaction.response.send_message(f"{user.name} added to ticket.", ephemeral=True)

@bot.tree.command(name="ticket_remove", description="Remove a user from the ticket")
async def ticket_remove_cmd(interaction: discord.Interaction, user: discord.Member):
    if not any(role.id == STAFF_ROLE_ID for role in interaction.user.roles) and not interaction.user.guild_permissions.manage_channels:
        return await interaction.response.send_message("You must be staff to do that.", ephemeral=True)
    if not interaction.channel.name.startswith("ticket-"):
        return await interaction.response.send_message("This must be used inside a ticket channel.", ephemeral=True)
    
    await interaction.channel.set_permissions(user, overwrite=None)
    await interaction.channel.send(f"➖ **User Removed:** {user.mention} (removed by {interaction.user.mention})")
    await interaction.response.send_message(f"{user.name} removed from ticket.", ephemeral=True)

def parse_duration(duration_str):
    duration_str = duration_str.strip().lower()
    if duration_str in ('permanent', 'perm', '0', 'forever'):
        return None
    units = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400, 'w': 604800}
    if duration_str[-1] in units:
        try:
            amount = int(duration_str[:-1])
            return amount * units[duration_str[-1]]
        except:
            pass
    try:
        return int(duration_str) * 60
    except:
        return None

@bot.tree.command(name="block", description="Block a user from creating tickets")
@app_commands.describe(
    user="User to block",
    duration="Duration e.g. 30m, 2h, 1d, 1w or 'permanent'",
    reason="Reason for blocking (optional)"
)
@app_commands.checks.has_permissions(administrator=True)
async def block_cmd(interaction: discord.Interaction, user: discord.Member, duration: str, reason: str = "No reason provided"):
    if user.guild_permissions.administrator:
        return await interaction.response.send_message("❌ You cannot block an administrator.", ephemeral=True)

    uid = str(user.id)
    now_ms = datetime.datetime.now().timestamp() * 1000
    seconds = parse_duration(duration)

    if seconds is None:
        expires_ms = float('inf')
        expires_ts = 9999999999999
        duration_display = "Permanent"
    else:
        expires_ms = now_ms + (seconds * 1000)
        expires_ts = int(expires_ms)
        duration_display = duration.upper()

    blocked_users[uid] = {
        'expires': expires_ts,
        'reason': reason,
        'guild_id': str(interaction.guild.id),
        'blocked_by': str(interaction.user.id)
    }
    save_blocked_users()

    try:
        dm_footer = get_guild_setting(interaction.guild, 'DM_FOOTER', DM_FOOTER)
        dm_embed = discord.Embed(
            title="🚫 You have been blocked from creating tickets",
            color=0xE74C3C
        )
        dm_embed.add_field(name="Server", value=interaction.guild.name, inline=True)
        dm_embed.add_field(name="Duration", value=duration_display, inline=True)
        dm_embed.add_field(name="Reason", value=reason, inline=False)
        dm_embed.set_footer(text=dm_footer)
        await user.send(embed=dm_embed)
    except:
        pass

    footer = get_guild_footer(interaction.guild)
    embed = discord.Embed(
        title="🚫 User Blocked",
        color=0xE74C3C
    )
    embed.add_field(name="User", value=user.mention, inline=True)
    embed.add_field(name="Duration", value=duration_display, inline=True)
    embed.add_field(name="Reason", value=reason, inline=False)
    embed.set_footer(text=footer)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="unblock", description="Unblock a user")
@app_commands.checks.has_permissions(administrator=True)
async def unblock_cmd(interaction: discord.Interaction, user: discord.User):
    uid = str(user.id)
    if uid in blocked_users:
        del blocked_users[uid]
        save_blocked_users()
        try: await user.send(f"You have been unblocked from creating tickets on **{interaction.guild.name}**.")
        except: pass
        await interaction.response.send_message(f"✅ {user.name} has been unblocked.", ephemeral=True)
    else:
        await interaction.response.send_message(f"{user.name} is not currently blocked.", ephemeral=True)

@bot.tree.command(name="role", description="Give or remove a role from a user")
@app_commands.describe(
    user="User to give role to",
    role="Role to assign"
)
@app_commands.checks.has_permissions(administrator=True)
async def role_cmd(interaction: discord.Interaction, user: discord.Member, role: discord.Role):
    if role >= interaction.guild.me.top_role:
        return await interaction.response.send_message(
            f"❌ Bot's role is below `{role.name}`. Please move the bot's role above this role first.",
            ephemeral=True
        )
    if role in user.roles:
        await user.remove_roles(role, reason=f"Removed by {interaction.user.name}")
        footer = get_guild_footer(interaction.guild)
        embed = discord.Embed(
            title="➖ Role Removed",
            color=0xE74C3C
        )
        embed.add_field(name="User", value=user.mention, inline=True)
        embed.add_field(name="Role", value=role.mention, inline=True)
        embed.set_footer(text=footer)
        await interaction.response.send_message(embed=embed)
    else:
        await user.add_roles(role, reason=f"Assigned by {interaction.user.name}")
        footer = get_guild_footer(interaction.guild)
        embed = discord.Embed(
            title="✅ Role Added",
            color=0x2ECC71
        )
        embed.add_field(name="User", value=user.mention, inline=True)
        embed.add_field(name="Role", value=role.mention, inline=True)
        embed.set_footer(text=footer)
        await interaction.response.send_message(embed=embed)

@bot.tree.command(name="rename", description="Rename the current ticket channel")
@app_commands.describe(name="New name for this ticket channel")
async def rename_cmd(interaction: discord.Interaction, name: str):
    if not interaction.channel.name.startswith("ticket-"):
        return await interaction.response.send_message("This command can only be used in a ticket channel.", ephemeral=True)
    
    is_staff = any(role.id == STAFF_ROLE_ID for role in interaction.user.roles) or interaction.user.guild_permissions.manage_channels
    if not is_staff:
        return await interaction.response.send_message("You must be staff to rename tickets.", ephemeral=True)
    
    old_name = interaction.channel.name
    new_name = f"ticket-{name.lower().replace(' ', '-')[:40]}"
    
    await interaction.channel.edit(name=new_name)
    
    ticket_data = get_ticket(interaction.channel.id)
    if ticket_data:
        ticket_data['channel_name'] = new_name
        save_tickets_data()
    
    embed = discord.Embed(color=discord.Color.blue(), description=f"📝 {interaction.user.mention} has renamed this ticket.\n`{old_name}` → `{new_name}`")
    await interaction.channel.send(embed=embed)
    await interaction.response.send_message(f"Ticket renamed to `{new_name}`", ephemeral=True)

def scan_for_emojis():
    """Scan all code and config files for Discord custom emojis."""
    emoji_pattern = re.compile(r'<(a)?:(\w+):(\d+)>')
    found_emojis = {}
    
    scan_extensions = ['.py', '.json', '.txt', '.yaml', '.yml', '.toml', '.cfg', '.ini']
    skip_dirs = {'.git', '.cache', '.pythonlibs', '__pycache__', 'node_modules', '.upm', '.local'}
    
    for root, dirs, files in os.walk('.'):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        
        for filename in files:
            if any(filename.endswith(ext) for ext in scan_extensions):
                filepath = os.path.join(root, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        matches = emoji_pattern.findall(content)
                        for match in matches:
                            animated = bool(match[0])
                            name = match[1]
                            emoji_id = match[2]
                            if emoji_id not in found_emojis:
                                found_emojis[emoji_id] = {
                                    'name': name,
                                    'id': emoji_id,
                                    'animated': animated
                                }
                except Exception:
                    pass
    
    return found_emojis

def update_config_emojis(emoji_mapping):
    """Update config.json with new emoji IDs."""
    global config_data, EMOJI
    try:
        with open(CONFIG_PATH, 'r') as f:
            config = json.load(f)
        
        updated_keys = []
        for key, value in config.items():
            if isinstance(value, str) and key.startswith('EMOJI_'):
                for old_id, new_emoji_str in emoji_mapping.items():
                    if old_id in value:
                        config[key] = new_emoji_str
                        updated_keys.append(key)
                        break
        
        if updated_keys:
            with open(CONFIG_PATH, 'w') as f:
                json.dump(config, f, indent=2)
            config_data = config
            EMOJI['SUPPORT'] = parse_emoji(get_config('EMOJI_SUPPORT'))
            EMOJI['CLAIM'] = parse_emoji(get_config('EMOJI_CLAIM'))
            EMOJI['UNCLAIM'] = parse_emoji(get_config('EMOJI_UNCLAIM'))
            EMOJI['CLOSE'] = parse_emoji(get_config('EMOJI_CLOSE'))
            EMOJI['BLOCK'] = parse_emoji(get_config('EMOJI_BLOCK'))
            EMOJI['ADD'] = parse_emoji(get_config('EMOJI_ADD'))
            EMOJI['REMOVE'] = parse_emoji(get_config('EMOJI_REMOVE'))
            EMOJI['REPORT'] = parse_emoji(get_config('EMOJI_REPORT')) or parse_emoji(get_config('EMOJI_BLOCK'))
            EMOJI['WELCOME'] = parse_emoji(get_config('EMOJI_WELCOME'))
            EMOJI['GIVEAWAY'] = parse_emoji(get_config('EMOJI_GIVEAWAY'))
            EMOJI['SPARKLES'] = parse_emoji(get_config('EMOJI_SPARKLES'))
        
        return updated_keys
    except Exception as e:
        print(f"Failed to update config: {e}")
        return []

def update_code_files_emojis(emoji_mapping):
    """Update emoji references in Python and JSON files."""
    updated_files = []
    scan_extensions = ['.py', '.json']
    skip_dirs = {'.git', '.cache', '.pythonlibs', '__pycache__', 'node_modules', '.upm', '.local', 'attached_assets'}
    
    for root, dirs, files in os.walk('.'):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        
        for filename in files:
            if any(filename.endswith(ext) for ext in scan_extensions):
                filepath = os.path.join(root, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    new_content = content
                    changed = False
                    for old_id, new_emoji_str in emoji_mapping.items():
                        old_pattern = re.compile(r'<a?:\w+:' + old_id + r'>')
                        if old_pattern.search(new_content):
                            new_content = old_pattern.sub(new_emoji_str, new_content)
                            changed = True
                    
                    if changed:
                        with open(filepath, 'w', encoding='utf-8') as f:
                            f.write(new_content)
                        updated_files.append(filepath)
                except Exception:
                    pass
    
    return updated_files

@bot.tree.command(name="emoji", description="Import all emojis from codebase into this server")
@app_commands.checks.has_permissions(manage_emojis=True)
async def emoji_import_cmd(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    
    found_emojis = scan_for_emojis()
    
    if not found_emojis:
        return await interaction.followup.send("No custom emojis found in the codebase.", ephemeral=True)
    
    existing_emoji_ids = {str(e.id) for e in interaction.guild.emojis}
    
    to_import = {eid: data for eid, data in found_emojis.items() if eid not in existing_emoji_ids}
    
    if not to_import:
        return await interaction.followup.send(f"All {len(found_emojis)} emojis found are already in this server!", ephemeral=True)
    
    imported = []
    failed = []
    emoji_mapping = {}
    
    import aiohttp
    async with aiohttp.ClientSession() as session:
        for emoji_id, data in to_import.items():
            ext = 'gif' if data['animated'] else 'png'
            url = f"https://cdn.discordapp.com/emojis/{emoji_id}.{ext}"
            
            try:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        image_data = await resp.read()
                        emoji = await interaction.guild.create_custom_emoji(
                            name=data['name'],
                            image=image_data,
                            reason=f"Imported via /emoji by {interaction.user}"
                        )
                        imported.append(f"{emoji} `{data['name']}`")
                        a_prefix = 'a' if emoji.animated else ''
                        emoji_mapping[emoji_id] = f"<{a_prefix}:{emoji.name}:{emoji.id}>"
                    else:
                        failed.append(f"`{data['name']}` (download failed)")
            except discord.HTTPException as e:
                if e.code == 30008:
                    failed.append(f"`{data['name']}` (emoji limit reached)")
                    break
                else:
                    failed.append(f"`{data['name']}` ({str(e)[:30]})")
            except Exception as e:
                failed.append(f"`{data['name']}` (error)")
    
    updated_config_keys = []
    updated_code_files = []
    if emoji_mapping:
        updated_config_keys = update_config_emojis(emoji_mapping)
        updated_code_files = update_code_files_emojis(emoji_mapping)
    
    result_lines = [f"**Emoji Import Results**\n"]
    result_lines.append(f"Found: {len(found_emojis)} | Already Exist: {len(found_emojis) - len(to_import)} | To Import: {len(to_import)}\n")
    
    if imported:
        result_lines.append(f"**Imported ({len(imported)}):**\n" + ", ".join(imported[:20]))
        if len(imported) > 20:
            result_lines.append(f"\n... and {len(imported) - 20} more")
    
    if updated_config_keys:
        result_lines.append(f"\n\n**Config Updated:** {', '.join(updated_config_keys)}")
    
    if updated_code_files:
        result_lines.append(f"\n\n**Code Files Updated:** {', '.join(updated_code_files)}")
    
    if failed:
        result_lines.append(f"\n\n**Failed ({len(failed)}):**\n" + ", ".join(failed[:10]))
    
    await interaction.followup.send("\n".join(result_lines), ephemeral=True)

# ========== PREFIX COMMANDS ==========

@bot.command(name="help")
async def prefix_help(ctx):
    guild_helpmenu_title = get_guild_setting(ctx.guild, 'HELPMENU_TITLE', HELPMENU_TITLE) or 'Tickets Help'
    embed = discord.Embed(color=0x0099FF, title=guild_helpmenu_title)

    embed.add_field(name='━━━━ 🛡️ Admin Commands ━━━━', value='\u200b', inline=False)
    embed.add_field(name=f'{PREFIX}panel [channel]', value='Create the ticket panel', inline=True)
    embed.add_field(name=f'{PREFIX}setticket <type> <category>', value='Set ticket category', inline=True)
    embed.add_field(name=f'{PREFIX}addstaff <role>', value='Set the staff role', inline=True)
    embed.add_field(name='/setup', value='Customize server branding', inline=True)
    embed.add_field(name='/setfooter <name>', value='Set custom footer name', inline=True)
    embed.add_field(name='/setstatus <type> <text>', value='Change bot status', inline=True)
    embed.add_field(name=f'{PREFIX}emoji', value='Import emojis to server', inline=True)

    embed.add_field(name='━━━━ 🎫 Ticket Commands ━━━━', value='\u200b', inline=False)
    embed.add_field(name=f'{PREFIX}close', value='Close current ticket', inline=True)
    embed.add_field(name=f'{PREFIX}rename <name>', value='Rename current ticket', inline=True)
    embed.add_field(name=f'{PREFIX}ticket_add <user>', value='Add user to ticket', inline=True)
    embed.add_field(name=f'{PREFIX}ticket_remove <user>', value='Remove user from ticket', inline=True)
    embed.add_field(name='/block <user> <duration> [reason]', value='Block user from tickets\n`30m` `2h` `1d` `1w` `permanent`', inline=True)
    embed.add_field(name=f'{PREFIX}unblock <user>', value='Unblock a user immediately', inline=True)

    embed.add_field(name='━━━━ 🌐 General Commands ━━━━', value='\u200b', inline=False)
    embed.add_field(name=f'{PREFIX}help', value='Show this help menu', inline=True)
    embed.add_field(name='/invite', value='Get bot invite link', inline=True)

    guild_help_footer = get_guild_setting(ctx.guild, 'HELP_FOOTER', HELP_FOOTER)
    embed.set_footer(text=f'{guild_help_footer} | Prefix: {PREFIX}')
    await ctx.send(embed=embed)

@bot.command(name="panel")
@commands.has_permissions(administrator=True)
async def prefix_panel(ctx, channel: discord.TextChannel = None):
    target = channel or ctx.channel
    guild_panel_title = get_guild_setting(ctx.guild, 'PANEL_TITLE', PANEL_TITLE)
    guild_panel_footer = get_guild_setting(ctx.guild, 'PANEL_FOOTER', PANEL_FOOTER)
    embed = discord.Embed(color=0x3498DB, title=f'{get_emoji_str("WELCOME") or ""} {guild_panel_title}')
    welcome_emoji = get_emoji_str('WELCOME') or '👋'
    giveaway_emoji = get_emoji_str('GIVEAWAY') or '🎉'
    sparkles_emoji = get_emoji_str('SPARKLES') or '✨'
    embed.description = build_panel_description(ctx.guild, welcome_emoji, giveaway_emoji, sparkles_emoji)
    embed.set_footer(text=guild_panel_footer)
    await target.send(embed=embed, view=PanelView())
    await ctx.send(f"Panel created in {target.mention}")

@bot.command(name="close")
async def prefix_close(ctx):
    is_staff = any(role.id == STAFF_ROLE_ID for role in ctx.author.roles) or ctx.author.guild_permissions.administrator
    if not is_staff:
        return await ctx.send("You must be staff to close tickets.")
    if not ctx.channel.name.startswith("ticket-"):
        return await ctx.send("This command must be used inside a ticket channel.")
    await ctx.send("Ticket closed. Deleting channel shortly...")
    await asyncio.sleep(3)
    await ctx.channel.delete()

@bot.command(name="ticket_add")
async def prefix_ticket_add(ctx, user: discord.Member):
    if not any(role.id == STAFF_ROLE_ID for role in ctx.author.roles) and not ctx.author.guild_permissions.manage_channels:
        return await ctx.send("You must be staff to do that.")
    if not ctx.channel.name.startswith("ticket-"):
        return await ctx.send("This must be used inside a ticket channel.")
    
    await ctx.channel.set_permissions(user, view_channel=True, send_messages=True)
    await ctx.channel.send(f"➕ **User Added:** {user.mention} (added by {ctx.author.mention})")

@bot.command(name="ticket_remove")
async def prefix_ticket_remove(ctx, user: discord.Member):
    if not any(role.id == STAFF_ROLE_ID for role in ctx.author.roles) and not ctx.author.guild_permissions.manage_channels:
        return await ctx.send("You must be staff to do that.")
    if not ctx.channel.name.startswith("ticket-"):
        return await ctx.send("This must be used inside a ticket channel.")
    
    await ctx.channel.set_permissions(user, overwrite=None)
    await ctx.channel.send(f"➖ **User Removed:** {user.mention} (removed by {ctx.author.mention})")

@bot.command(name="unblock")
async def prefix_unblock(ctx, user: discord.User):
    if not any(role.id == STAFF_ROLE_ID for role in ctx.author.roles) and not ctx.author.guild_permissions.administrator:
        return await ctx.send("You must be staff to do that.")
    uid = str(user.id)
    if uid in blocked_users:
        del blocked_users[uid]
        save_blocked_users()
        try: await user.send(f"You have been unblocked from creating tickets on **{ctx.guild.name}**.")
        except: pass
        await ctx.send(f"{user.name} has been unblocked.")
    else:
        await ctx.send(f"{user.name} is not currently blocked.")

@bot.command(name="rename")
async def prefix_rename(ctx, *, name: str = None):
    if not ctx.channel.name.startswith("ticket-"):
        return await ctx.send("This command can only be used in a ticket channel.")
    
    is_staff = any(role.id == STAFF_ROLE_ID for role in ctx.author.roles) or ctx.author.guild_permissions.manage_channels
    if not is_staff:
        return await ctx.send("You must be staff to rename tickets.")
    
    if not name:
        return await ctx.send(f"Usage: `{PREFIX}rename <new name>`")
    
    old_name = ctx.channel.name
    new_name = f"ticket-{name.lower().replace(' ', '-')[:40]}"
    
    await ctx.channel.edit(name=new_name)
    
    ticket_data = get_ticket(ctx.channel.id)
    if ticket_data:
        ticket_data['channel_name'] = new_name
        save_tickets_data()
    
    embed = discord.Embed(color=discord.Color.blue(), description=f"📝 {ctx.author.mention} has renamed this ticket.\n`{old_name}` → `{new_name}`")
    await ctx.send(embed=embed)

@bot.command(name="emoji")
@commands.has_permissions(manage_emojis=True)
async def prefix_emoji(ctx):
    msg = await ctx.send("Scanning for emojis...")
    
    found_emojis = scan_for_emojis()
    
    if not found_emojis:
        return await msg.edit(content="No custom emojis found in codebase.")
    
    existing_emojis = {str(e.id): e for e in ctx.guild.emojis}
    to_import = {eid: data for eid, data in found_emojis.items() if eid not in existing_emojis}
    
    if not to_import:
        return await msg.edit(content=f"All {len(found_emojis)} emojis already exist in this server.")
    
    imported = []
    failed = []
    emoji_mapping = {}
    
    for emoji_id, emoji_data in to_import.items():
        ext = 'gif' if emoji_data['animated'] else 'png'
        url = f"https://cdn.discordapp.com/emojis/{emoji_id}.{ext}"
        
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        image_data = await resp.read()
                        new_emoji = await ctx.guild.create_custom_emoji(
                            name=emoji_data['name'],
                            image=image_data
                        )
                        imported.append(emoji_data['name'])
                        prefix = 'a' if emoji_data['animated'] else ''
                        emoji_mapping[emoji_id] = f"<{prefix}:{new_emoji.name}:{new_emoji.id}>"
                    else:
                        failed.append(emoji_data['name'])
        except Exception as e:
            failed.append(f"{emoji_data['name']} ({str(e)[:30]})")
    
    if emoji_mapping:
        updated_config_keys = update_config_emojis(emoji_mapping)
        updated_code_files = update_code_files_emojis(emoji_mapping)
    
    result_lines = [f"**Emoji Import Results**\n"]
    result_lines.append(f"Found: {len(found_emojis)} | Already Exist: {len(found_emojis) - len(to_import)} | To Import: {len(to_import)}\n")
    
    if imported:
        result_lines.append(f"**Imported ({len(imported)}):**\n" + ", ".join(imported[:20]))
        if len(imported) > 20:
            result_lines.append(f"\n... and {len(imported) - 20} more")
    
    if failed:
        result_lines.append(f"\n\n**Failed ({len(failed)}):**\n" + ", ".join(failed[:10]))
    
    await msg.edit(content="\n".join(result_lines))

if __name__ == "__main__":
    @bot.event
    async def on_ready():
        print(f'{bot.user} is ready!')
        cleaned = 0
        for channel_id in list(tickets_data.keys()):
            ticket = tickets_data[channel_id]
            guild = bot.get_guild(ticket.get('guild_id'))
            if guild:
                channel = guild.get_channel(int(channel_id))
                if not channel:
                    del tickets_data[channel_id]
                    cleaned += 1
        if cleaned > 0:
            save_tickets_data()
            print(f"Cleaned up {cleaned} stale ticket entries.")
        print(f"Tracking {len(tickets_data)} active tickets.")

    @bot.event
    async def on_message(message):
        if message.author.bot:
            return
            
        if message.content.lower().startswith(f"{PREFIX}close"):
            is_staff = any(role.id == STAFF_ROLE_ID for role in message.author.roles) or message.author.guild_permissions.administrator
            if not is_staff:
                return await message.channel.send("You must be staff to close tickets.")
            
            # Fake interaction for close_ticket compatibility
            class MockInteraction:
                def __init__(self, m):
                    self.channel = m.channel
                    self.guild = m.guild
                    self.user = m.author
                    self._response = self
                    self.followup = self
                async def send_message(self, content, ephemeral=False):
                    await self.channel.send(content)
                async def send(self, content, ephemeral=False):
                    await self.channel.send(content)
                def is_done(self):
                    return True

                @property
                def response(self):
                    return self._response
                
            await close_ticket(MockInteraction(message), f"Closed via {PREFIX}close by {message.author.name}")
        
        await bot.process_commands(message)

    bot.run(BOT_TOKEN)
