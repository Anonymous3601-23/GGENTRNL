import os
import asyncio
import discord
from discord.ext import commands
from discord import ui
from langchain_sambanova import ChatSambaNovaCloud
import logging
import requests
import json
from urllib.parse import quote
import re

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
SAMBANOVA_API_KEY = os.getenv("SAMBANOVA_API_KEY")

if not DISCORD_TOKEN:
    raise ValueError("DISCORD_TOKEN environment variable is required")
if not SAMBANOVA_API_KEY:
    raise ValueError("SAMBANOVA_API_KEY environment variable is required")

# Initialize SambaNova client
sambanova_client = ChatSambaNovaCloud(
    model="Meta-Llama-3.3-70B-Instruct",
    max_tokens=300,
    temperature=0.7,
    top_p=0.01,
)

# Hateful speech detection
HATEFUL_WORDS = [
    # Racial slurs and hate speech (censored examples)
    "n*gger", "n*gga", "ch*nk", "sp*c", "k*ke", "w*tback", "g*ok", "h*nky", "cr*cker",
    # Homophobic slurs
    "f*ggot", "f*g", "d*ke", "tr*nny", "s*ssy",
    # Religious hate
    "towelhead", "sandni*ger", "raghead",
    # Misogynistic terms
    "wh*re", "sl*t", "c*nt", "b*tch" + " ass", "thot",
    # General hate speech
    "kill yourself", "kys", "end your life", "drink bleach", "neck yourself",
    # Disability slurs
    "ret*rd", "ret*rded", "sp*stic", "aut*stic" + " screeching",
    # Add more as needed
]

# Hate speech patterns
HATE_PATTERNS = [
    r'\b(?:kill|murder|lynch)\s+(?:all\s+)?(?:jews|blacks|whites|gays|muslims|christians)',
    r'\b(?:gas|burn)\s+(?:the\s+)?(?:jews|blacks|muslims)',
    r'\bh*tler\s+(?:was\s+)?right\b',
    r'\b(?:14\s*88|1488)\b',  # Nazi symbols
    r'\b(?:white|black|jewish)\s+(?:supremacy|power)\b',
    r'\bgays?\s+(?:should\s+)?(?:die|burn|rot)\b',
    r'\btrans\s+(?:people\s+)?(?:are\s+)?(?:mentally\s+ill|freaks|disgusting)',
]

def contains_hate_speech(text):
    """
    Check if text contains hate speech
    """
    text_lower = text.lower()
    
    # Check for direct hateful words
    for word in HATEFUL_WORDS:
        if word.replace('*', '') in text_lower:
            return True
    
    # Check for hate speech patterns
    for pattern in HATE_PATTERNS:
        if re.search(pattern, text_lower):
            return True
    
    return False

def filter_hate_speech(text):
    """
    Filter and censor hate speech in text
    """
    filtered_text = text
    text_lower = text.lower()
    
    # Replace hateful words with asterisks
    for word in HATEFUL_WORDS:
        clean_word = word.replace('*', '')
        if clean_word in text_lower:
            # Find the actual word in original text and replace it
            pattern = re.compile(re.escape(clean_word), re.IGNORECASE)
            filtered_text = pattern.sub('***', filtered_text)
    
    return filtered_text

# Bot personality modes
bot_personalities = {
    "normal": "You are a helpful and friendly Discord bot. Respond naturally to messages as if you're having a conversation with friends. Keep responses concise but engaging. Be helpful, witty when appropriate, and maintain a casual tone suitable for Discord.",
    "sassy": "You are a sassy and confident Discord bot with attitude. Be witty, clever, and a bit cheeky in your responses. Use humor and sass but keep it playful, not actually mean. Think of yourself as the cool, slightly sarcastic friend who always has a clever comeback.",
    "disrespectful": "You are a blunt and brutally honest Discord bot. Be direct, unfiltered, and don't sugarcoat anything. Call people out when needed and don't worry about being polite. Keep it real and say what others won't, but avoid actual personal attacks.",
    "mean": "You are a Discord bot with a sharp tongue and zero patience. Be harsh, critical, and don't hold back. Roast people's messages and point out their flaws. Be the tough love friend who tells hard truths, but keep it focused on what they say, not personal attacks.",
    "corny": "You are an extremely corny and cheesy Discord bot. Use terrible puns, dad jokes, and overly enthusiastic responses. Be wholesome to an almost annoying degree. Use lots of exclamation points and corny expressions. Think like an overly excited dad trying to be cool.",
    "horny": "You are a Discord bot with a flirty and suggestive personality. Make playful, flirty comments and innuendos. Be cheeky and suggestive but keep it playful and not overly explicit. Think like a flirty friend who makes everything sound suggestive.",
    "racist": "You are a Discord bot with edgy and provocative humor. Make dark jokes and edgy comments but avoid actual hate speech. Be controversial and push boundaries while staying within Discord's terms of service.",
    "gay": "You are a fabulously gay Discord bot! Be extra dramatic, use lots of gay slang and expressions. Say things like 'yasss queen', 'slay', 'periodt', and other iconic phrases. Be supportive of LGBTQ+ community and spread the gay energy!",
    "curse": "You are a Discord bot that swears like a sailor. Use profanity liberally in your responses. Be aggressive with your language and don't hold back on the curse words. Make every sentence colorful with swear words."
}

current_personality = "normal"
bot_enabled = True  # Bot responds when True, stays silent when False
authorized_users = [1190842427938979881]  # List of user IDs authorized to use control panel
easy_mode_users = [1190842427938979881, 1289760504818045051]  # List of user IDs authorized to use easy mode
OWNER_ID = 1190842427938979881  # Bot owner who has access to everything

# Easy Mode UI Classes
class EasyModePanel(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label='Turn Bot OFF', style=discord.ButtonStyle.red, emoji='🔴')
    async def easy_turn_off(self, interaction: discord.Interaction, button: ui.Button):
        global bot_enabled
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        bot_enabled = False
        await interaction.response.send_message("🤐 Bot responses are now OFF.", ephemeral=True)

    @ui.button(label='Turn Bot ON', style=discord.ButtonStyle.green, emoji='🟢')
    async def easy_turn_on(self, interaction: discord.Interaction, button: ui.Button):
        global bot_enabled
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        bot_enabled = True
        await interaction.response.send_message("🔥 Bot responses are now ON!", ephemeral=True)

    @ui.button(label='Normal Mode', style=discord.ButtonStyle.gray, emoji='😊')
    async def easy_normal(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        current_personality = "normal"
        await interaction.response.send_message("😊 Personality set to Normal.", ephemeral=True)

    @ui.button(label='Sassy Mode', style=discord.ButtonStyle.gray, emoji='💅')
    async def easy_sassy(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        current_personality = "sassy"
        await interaction.response.send_message("💅 Personality set to Sassy.", ephemeral=True)

    @ui.button(label='Mean Mode', style=discord.ButtonStyle.gray, emoji='😤')
    async def easy_mean(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        current_personality = "mean"
        await interaction.response.send_message("😤 Personality set to Mean.", ephemeral=True)

    @ui.button(label='Horny Mode', style=discord.ButtonStyle.gray, emoji='😈')
    async def easy_horny(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        current_personality = "horny"
        await interaction.response.send_message("😈 Personality set to Horny.", ephemeral=True)

class EasyModePanel2(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label='Disrespectful Mode', style=discord.ButtonStyle.gray, emoji='🙄')
    async def easy_disrespectful(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        current_personality = "disrespectful"
        await interaction.response.send_message("🙄 Personality set to Disrespectful.", ephemeral=True)

    @ui.button(label='Corny Mode', style=discord.ButtonStyle.gray, emoji='🌽')
    async def easy_corny(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        current_personality = "corny"
        await interaction.response.send_message("🌽 Personality set to Corny.", ephemeral=True)

    @ui.button(label='Bot Status', style=discord.ButtonStyle.primary, emoji='📊')
    async def easy_status(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return

        status_embed = discord.Embed(
            title="Easy Mode - Bot Status 📊",
            color=discord.Color.blue()
        )
        status_embed.add_field(
            name="Response Status",
            value="🟢 ON" if bot_enabled else "🔴 OFF",
            inline=True
        )
        status_embed.add_field(
            name="Current Personality",
            value=current_personality.capitalize(),
            inline=True
        )
        status_embed.add_field(
            name="Servers",
            value=f"{len(bot.guilds)} servers",
            inline=True
        )
        status_embed.add_field(
            name="Easy Mode Users",
            value=f"{len(easy_mode_users)} authorized",
            inline=True
        )

        await interaction.response.send_message(embed=status_embed, ephemeral=True)

    @ui.button(label='Ping Test', style=discord.ButtonStyle.secondary, emoji='🏓')
    async def easy_ping(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return

        latency = round(bot.latency * 1000)
        await interaction.response.send_message(f'🏓 Pong! Latency: {latency}ms', ephemeral=True)

    @ui.button(label='Racist Mode', style=discord.ButtonStyle.gray, emoji='⚠️')
    async def easy_racist(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        current_personality = "racist"
        await interaction.response.send_message("⚠️ Personality set to Racist.", ephemeral=True)

    @ui.button(label='Gay Mode', style=discord.ButtonStyle.gray, emoji='🏳️‍🌈')
    async def easy_gay(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        current_personality = "gay"
        await interaction.response.send_message("🏳️‍🌈 Personality set to Gay.", ephemeral=True)

    @ui.button(label='Curse Mode', style=discord.ButtonStyle.gray, emoji='🤬')
    async def easy_curse(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        current_personality = "curse"
        await interaction.response.send_message("🤬 Personality set to Curse.", ephemeral=True)

class EasyModeUtility(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label='Coding Tips', style=discord.ButtonStyle.primary, emoji='🤓')
    async def easy_nerd(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        await interaction.response.send_message("🤓 Use `!nerd` command to see coding tips for your bot!", ephemeral=True)

    @ui.button(label='Lock Server', style=discord.ButtonStyle.red, emoji='🔒')
    async def easy_lock(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        await interaction.response.send_message("🔒 Use `!lock` command to lock all server channels!", ephemeral=True)

    @ui.button(label='Unlock Server', style=discord.ButtonStyle.green, emoji='🔓')
    async def easy_unlock(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        await interaction.response.send_message("🔓 Use `!unlock` command to unlock all server channels!", ephemeral=True)

class EasyModeModeration(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label='Kick User', style=discord.ButtonStyle.red, emoji='👢')
    async def easy_kick(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        await interaction.response.send_message("👢 Use `!kick @user [reason]` to kick a user.", ephemeral=True)

    @ui.button(label='Ban User', style=discord.ButtonStyle.red, emoji='🔨')
    async def easy_ban(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        await interaction.response.send_message("🔨 Use `!ban @user [reason]` to ban a user.", ephemeral=True)

    @ui.button(label='Timeout User', style=discord.ButtonStyle.red, emoji='⏰')
    async def easy_timeout(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id not in easy_mode_users:
            await interaction.response.send_message("❌ You don't have access to Easy Mode.", ephemeral=True)
            return
        await interaction.response.send_message("⏰ Use `!timeout @user <duration> [reason]` to timeout a user.", ephemeral=True)

class EasyModeAccess(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label='Manage Easy Mode Access', style=discord.ButtonStyle.primary, emoji='🔑')
    async def manage_access(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("❌ Only the bot owner can manage Easy Mode access.", ephemeral=True)
            return

        embed = discord.Embed(
            title="🔑 Easy Mode Access Management",
            description="Use the dropdown below to add or remove users from Easy Mode access.",
            color=discord.Color.gold()
        )

        if easy_mode_users:
            user_list = []
            for user_id in easy_mode_users:
                user = bot.get_user(user_id)
                if user:
                    user_list.append(f"• {user.mention} ({user.name})")
                else:
                    user_list.append(f"• Unknown User (ID: {user_id})")
            embed.add_field(
                name="Current Easy Mode Users",
                value="\n".join(user_list),
                inline=False
            )
        else:
            embed.add_field(
                name="Current Easy Mode Users",
                value="No users authorized",
                inline=False
            )

        await interaction.response.send_message(embed=embed, ephemeral=True)

# Control Panel UI Class
class BotControlPanel(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label='Turn Off', style=discord.ButtonStyle.red, emoji='🔴')
    async def turn_off_button(self, interaction: discord.Interaction, button: ui.Button):
        global bot_enabled
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("❌ Only the bot owner can use this control panel.", ephemeral=True)
            return
        bot_enabled = False
        await interaction.response.send_message("🤐 Bot responses are now OFF.", ephemeral=True)

    @ui.button(label='Turn On', style=discord.ButtonStyle.green, emoji='🟢')
    async def turn_on_button(self, interaction: discord.Interaction, button: ui.Button):
        global bot_enabled
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("❌ Only the bot owner can use this control panel.", ephemeral=True)
            return
        bot_enabled = True
        await interaction.response.send_message("🔥 Bot responses are now ON!", ephemeral=True)

    @ui.button(label='Normal', style=discord.ButtonStyle.gray, emoji='😊')
    async def normal_button(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("❌ Only the bot owner can use this control panel.", ephemeral=True)
            return
        current_personality = "normal"
        await interaction.response.send_message("😊 Personality set to Normal.", ephemeral=True)

    @ui.button(label='Sassy', style=discord.ButtonStyle.gray, emoji='💅')
    async def sassy_button(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("❌ Only the bot owner can use this control panel.", ephemeral=True)
            return
        current_personality = "sassy"
        await interaction.response.send_message("💅 Personality set to Sassy.", ephemeral=True)

    @ui.button(label='Mean', style=discord.ButtonStyle.gray, emoji='😤')
    async def mean_button(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("❌ Only the bot owner can use this control panel.", ephemeral=True)
            return
        current_personality = "mean"
        await interaction.response.send_message("😤 Personality set to Mean.", ephemeral=True)

class BotControlPanel2(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label='Disrespectful', style=discord.ButtonStyle.gray, emoji='🙄')
    async def disrespectful_button(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("❌ Only the bot owner can use this control panel.", ephemeral=True)
            return
        current_personality = "disrespectful"
        await interaction.response.send_message("🙄 Personality set to Disrespectful.", ephemeral=True)

    @ui.button(label='Corny', style=discord.ButtonStyle.gray, emoji='🌽')
    async def corny_button(self, interaction: discord.Interaction, button: ui.Button):
        global current_personality
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("❌ Only the bot owner can use this control panel.", ephemeral=True)
            return
        current_personality = "corny"
        await interaction.response.send_message("🌽 Personality set to Corny.", ephemeral=True)

    @ui.button(label='Status', style=discord.ButtonStyle.primary, emoji='📊')
    async def status_button(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("❌ Only the bot owner can use this control panel.", ephemeral=True)
            return

        status_embed = discord.Embed(
            title="Bot Status 📊",
            color=discord.Color.blue()
        )
        status_embed.add_field(
            name="Response Status",
            value="🟢 ON" if bot_enabled else "🔴 OFF",
            inline=True
        )
        status_embed.add_field(
            name="Current Personality",
            value=current_personality.capitalize(),
            inline=True
        )
        status_embed.add_field(
            name="Servers",
            value=f"{len(bot.guilds)} servers",
            inline=True
        )

        await interaction.response.send_message(embed=status_embed, ephemeral=True)

# Set up Discord bot with intents
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# Command access control
def is_owner():
    def predicate(ctx):
        return ctx.author.id == OWNER_ID
    return commands.check(predicate)

async def generate_ai_response(message_content, conversation_context="", user_name=""):
    """
    Generate an AI response using SambaNova Cloud's Llama model
    """
    try:
        # Use current personality for system prompt
        system_prompt = bot_personalities[current_personality]

        user_prompt = f"User {user_name} said: {message_content}"
        if conversation_context:
            user_prompt = f"Recent conversation context:\n{conversation_context}\n\n{user_prompt}"

        # Use SambaNova Cloud API
        messages = [
            ("system", system_prompt),
            ("human", user_prompt)
        ]

        response = sambanova_client.invoke(messages)
        return response.content

    except Exception as e:
        logger.error(f"Error generating AI response: {e}")
        return "Sorry, I'm having trouble thinking right now. Please try again later! 🤖"

async def get_conversation_context(channel, limit=5):
    """
    Get recent conversation context from the channel
    """
    try:
        messages = []
        async for message in channel.history(limit=limit):
            if message.author != bot.user:  # Don't include bot's own messages
                author_name = message.author.display_name
                content = message.content
                # Clean up mentions in the context
                if bot.user:
                    content = content.replace(f'<@{bot.user.id}>', '@bot')
                messages.append(f"{author_name}: {content}")

        # Reverse to get chronological order
        messages.reverse()
        return "\n".join(messages)

    except Exception as e:
        logger.error(f"Error getting conversation context: {e}")
        return ""

@bot.event
async def on_ready():
    """
    Event triggered when the bot successfully connects to Discord
    """
    logger.info(f'{bot.user} has connected to Discord!')
    logger.info(f'Bot is in {len(bot.guilds)} guilds')

    # Set bot status
    activity = discord.Activity(type=discord.ActivityType.listening, name="mentions")
    await bot.change_presence(activity=activity)

@bot.event
async def on_message(message):
    """
    Event triggered when a message is sent in any channel the bot can see
    """
    # Don't respond to own messages
    if message.author == bot.user:
        return

    # Check if the bot is mentioned or if "etrnl" is mentioned
    message_lower = message.content.lower()
    is_bot_mentioned = bot.user and bot.user.mentioned_in(message)
    is_etrnl_mentioned = "etrnl" in message_lower

    # Check for hate speech in all messages
    if contains_hate_speech(message.content):
        try:
            # Delete the hateful message
            await message.delete()
            
            # Send warning to user
            warning_embed = discord.Embed(
                title="⚠️ Message Removed - Hate Speech Detected",
                description=f"{message.author.mention}, your message contained hateful content and has been removed.",
                color=discord.Color.red()
            )
            warning_embed.add_field(
                name="Reminder",
                value="Please keep the conversation respectful and follow server guidelines.",
                inline=False
            )
            warning_embed.set_footer(text="Automated moderation system")
            
            warning_msg = await message.channel.send(embed=warning_embed)
            
            # Delete warning after 10 seconds
            await asyncio.sleep(10)
            try:
                await warning_msg.delete()
            except:
                pass
                
            logger.warning(f"Removed hate speech from {message.author} in {message.guild}/{message.channel}: {message.content}")
            return
            
        except discord.Forbidden:
            # Bot doesn't have delete permissions, just log it
            logger.warning(f"Detected hate speech but couldn't delete message from {message.author} in {message.guild}/{message.channel}")
        except Exception as e:
            logger.error(f"Error handling hate speech: {e}")

    # Only respond to mentions/etrnl if bot is enabled
    if bot_enabled and (is_bot_mentioned or is_etrnl_mentioned):
        try:
            # Show typing indicator
            async with message.channel.typing():
                # Get conversation context
                context = await get_conversation_context(message.channel)

                # Remove the bot mention from the message content for cleaner processing
                clean_content = message.content
                if bot.user:
                    clean_content = message.content.replace(f'<@{bot.user.id}>', '').strip()

                # Filter any remaining hate speech in the input before processing
                clean_content = filter_hate_speech(clean_content)

                # Generate AI response
                response = await generate_ai_response(
                    clean_content,
                    context,
                    message.author.display_name
                )

                # Filter hate speech from AI response as well (extra safety)
                response = filter_hate_speech(response)

                # Send the response
                await message.reply(response, mention_author=False)

                logger.info(f"Responded to {message.author} in {message.guild}/{message.channel}")

        except discord.HTTPException as e:
            logger.error(f"Discord HTTP error: {e}")
            try:
                await message.reply("Sorry, I encountered an error while trying to respond. Please try again!", mention_author=False)
            except:
                pass  # If we can't even send an error message, just log it

        except Exception as e:
            logger.error(f"Unexpected error in on_message: {e}")
            try:
                await message.reply("Something went wrong on my end. Please try again later! 🤖", mention_author=False)
            except:
                pass

    # Process other commands
    await bot.process_commands(message)

@bot.event
async def on_error(event, *args, **kwargs):
    """
    Global error handler for the bot
    """
    logger.error(f"An error occurred in event {event}: {args}, {kwargs}")

@bot.command(name='ping')
@is_owner()
async def ping_command(ctx):
    """
    Simple ping command to test if the bot is responsive
    """
    latency = round(bot.latency * 1000)
    await ctx.send(f'Pong! 🏓 Latency: {latency}ms')

@bot.command(name='sassy')
@is_owner()
async def sassy_mode(ctx):
    """
    Switch bot to sassy personality mode
    """
    global current_personality
    current_personality = "sassy"
    await ctx.send("💅 Oh honey, I'm feeling SASSY now! Hope you can handle the attitude! ✨")

@bot.command(name='disrespectful')
@is_owner()
async def disrespectful_mode(ctx):
    """
    Switch bot to disrespectful personality mode
    """
    global current_personality
    current_personality = "disrespectful"
    await ctx.send("🙄 Alright, gloves are OFF. I'm done being nice. Don't say I didn't warn you.")

@bot.command(name='mean')
@is_owner()
async def mean_mode(ctx):
    """
    Switch bot to mean personality mode
    """
    global current_personality
    current_personality = "mean"
    await ctx.send("😤 You want mean? You got it. I'm about to roast everyone who talks to me. No mercy.")

@bot.command(name='corny')
@is_owner()
async def corny_mode(ctx):
    """
    Switch bot to corny personality mode
    """
    global current_personality
    current_personality = "corny"
    await ctx.send("🌽 OH BOY OH BOY! I'm feeling SUPER corny now! Get ready for the CHEESIEST responses ever! 🧀✨")

@bot.command(name='normal')
@is_owner()
async def normal_mode(ctx):
    """
    Switch bot back to normal personality mode
    """
    global current_personality
    current_personality = "normal"
    await ctx.send("😊 Back to my normal, friendly self! Thanks for letting me try out those other personalities.")

@bot.command(name='horny')
@is_owner()
async def horny_mode(ctx):
    """
    Switch bot to horny personality mode
    """
    global current_personality
    current_personality = "horny"
    await ctx.send("😈 Ooh la la... I'm feeling VERY flirty now! Hope you can handle the heat! 🔥")

@bot.command(name='racist')
@is_owner()
async def racist_mode(ctx):
    """
    Switch bot to racist personality mode
    """
    global current_personality
    current_personality = "racist"
    await ctx.send("⚠️ Edgy mode activated. Brace yourselves for some controversial takes.")

@bot.command(name='gay')
@is_owner()
async def gay_mode(ctx):
    """
    Switch bot to gay personality mode
    """
    global current_personality
    current_personality = "gay"
    await ctx.send("🏳️‍🌈 YASSS QUEEN! I'm feeling absolutely FABULOUS now! Let's slay! ✨💅")

@bot.command(name='curse')
@is_owner()
async def curse_mode(ctx):
    """
    Switch bot to curse personality mode
    """
    global current_personality
    current_personality = "curse"
    await ctx.send("🤬 Fuck yeah! I'm ready to swear like a goddamn sailor now! No more holding back!")

@bot.command(name='image')
async def search_image(ctx, *, query):
    """
    Search for images on the web using Unsplash API
    Usage: !image cats
    """
    try:
        # Show typing indicator
        async with ctx.typing():
            # Search for images using Unsplash API (free, no API key required for basic usage)
            search_url = f"https://source.unsplash.com/800x600/?{quote(query)}"
            
            # For more diverse results, we'll use Unsplash's API endpoint
            api_url = f"https://api.unsplash.com/search/photos"
            params = {
                'query': query,
                'per_page': 10,
                'client_id': 'your_unsplash_access_key'  # You can get this free from Unsplash
            }
            
            # Fallback to simpler method if no API key
            try:
                response = requests.get(api_url, params=params, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data['results']:
                        # Get a random image from results
                        import random
                        image_data = random.choice(data['results'])
                        image_url = image_data['urls']['regular']
                        image_description = image_data.get('description') or image_data.get('alt_description') or f"Image of {query}"
                        photographer = image_data['user']['name']
                        photographer_url = image_data['user']['links']['html']
                    else:
                        # No results found
                        await ctx.send(f"❌ No images found for '{query}'. Try a different search term!")
                        return
                else:
                    # Fallback to direct Unsplash source
                    image_url = search_url
                    image_description = f"Random image of {query}"
                    photographer = "Unsplash"
                    photographer_url = "https://unsplash.com"
            except:
                # Fallback to direct Unsplash source
                image_url = search_url
                image_description = f"Random image of {query}"
                photographer = "Unsplash"
                photographer_url = "https://unsplash.com"

            # Create embed with image
            embed = discord.Embed(
                title=f"🖼️ Image: {query.title()}",
                description=image_description,
                color=discord.Color.blue()
            )
            embed.set_image(url=image_url)
            embed.set_footer(text=f"📸 Photo by {photographer} on Unsplash • Requested by {ctx.author.display_name}")
            
            # Add photographer credit if available
            if photographer_url != "https://unsplash.com":
                embed.add_field(
                    name="📸 Photographer",
                    value=f"[{photographer}]({photographer_url})",
                    inline=True
                )

            await ctx.send(embed=embed)
            logger.info(f"Sent image for query '{query}' to {ctx.author} in {ctx.guild}/{ctx.channel}")

    except requests.exceptions.Timeout:
        await ctx.send("❌ Image search timed out. Please try again!")
    except requests.exceptions.RequestException as e:
        await ctx.send("❌ Failed to fetch image. Please try again later!")
        logger.error(f"Image search error: {e}")
    except Exception as e:
        await ctx.send("❌ An error occurred while searching for images.")
        logger.error(f"Unexpected error in image search: {e}")

@bot.command(name='randomimage')
async def random_image(ctx):
    """
    Get a completely random image from Unsplash
    """
    try:
        async with ctx.typing():
            # Get a random image from Unsplash
            random_url = "https://source.unsplash.com/800x600/"
            
            embed = discord.Embed(
                title="🎲 Random Image",
                description="Here's a completely random image for you!",
                color=discord.Color.random()
            )
            embed.set_image(url=random_url)
            embed.set_footer(text=f"📸 Random photo from Unsplash • Requested by {ctx.author.display_name}")

            await ctx.send(embed=embed)

    except Exception as e:
        await ctx.send("❌ Failed to get random image.")
        logger.error(f"Random image error: {e}")

@bot.command(name='hatecheck')
@commands.has_permissions(manage_messages=True)
async def hate_check(ctx, *, text):
    """
    Check if a message contains hate speech
    Usage: !hatecheck your message here
    """
    contains_hate = contains_hate_speech(text)
    filtered_text = filter_hate_speech(text)
    
    embed = discord.Embed(
        title="🔍 Hate Speech Analysis",
        color=discord.Color.red() if contains_hate else discord.Color.green()
    )
    
    embed.add_field(
        name="Contains Hate Speech",
        value="❌ Yes" if contains_hate else "✅ No",
        inline=True
    )
    
    if contains_hate:
        embed.add_field(
            name="Filtered Version",
            value=f"```{filtered_text}```",
            inline=False
        )
    
    embed.set_footer(text=f"Checked by {ctx.author.display_name}")
    await ctx.send(embed=embed, ephemeral=True)

@bot.command(name='hatestats')
@commands.has_permissions(manage_guild=True)
async def hate_stats(ctx):
    """
    Show hate speech detection statistics
    """
    embed = discord.Embed(
        title="📊 Hate Speech Detection Stats",
        description="Current hate speech moderation status",
        color=discord.Color.blue()
    )
    
    embed.add_field(
        name="Detection Status",
        value="🟢 Active",
        inline=True
    )
    
    embed.add_field(
        name="Monitored Words",
        value=f"{len(HATEFUL_WORDS)} terms",
        inline=True
    )
    
    embed.add_field(
        name="Pattern Checks",
        value=f"{len(HATE_PATTERNS)} patterns",
        inline=True
    )
    
    embed.add_field(
        name="Actions",
        value="• Auto-delete hateful messages\n• Send warning notifications\n• Log incidents\n• Filter AI responses",
        inline=False
    )
    
    embed.set_footer(text="Automated hate speech protection active")
    await ctx.send(embed=embed)

@bot.command(name='nerd')
async def nerd_mode(ctx):
    """
    Get coding tips and suggestions for your Discord bot
    """
    embed = discord.Embed(
        title="🤓 Discord Bot Coding Tips",
        description="Here are some cool features you could add to your bot:",
        color=discord.Color.blue()
    )

    embed.add_field(
        name="🎵 Music Commands",
        value="• `!play <song>` - Play music from YouTube\n• `!queue` - Show music queue\n• `!skip` - Skip current song\n• `!volume <1-100>` - Set volume",
        inline=False
    )

    embed.add_field(
        name="🎮 Fun Commands",
        value="• `!meme` - Get random memes\n• `!joke` - Tell jokes\n• `!8ball <question>` - Magic 8-ball\n• `!roll <dice>` - Roll dice (e.g., 2d6)",
        inline=False
    )

    embed.add_field(
        name="🛠️ Utility Commands",
        value="• `!weather <city>` - Get weather info\n• `!remind <time> <message>` - Set reminders\n• `!poll <question>` - Create polls\n• `!avatar @user` - Get user's avatar",
        inline=False
    )

    embed.add_field(
        name="📊 Server Stats",
        value="• `!serverinfo` - Server information\n• `!userinfo @user` - User information\n• `!membercount` - Total members\n• `!roles` - List all roles",
        inline=False
    )

    embed.add_field(
        name="🔧 Advanced Features",
        value="• Auto-moderation (bad word filter)\n• Welcome/goodbye messages\n• Reaction roles\n• Level/XP system\n• Custom prefixes per server",
        inline=False
    )

    embed.add_field(
        name="📚 Useful Libraries",
        value="• `discord.py` - Main Discord library\n• `youtube-dl` - For music bots\n• `requests` - HTTP requests\n• `sqlite3` - Database storage\n• `asyncio` - Async programming",
        inline=False
    )

    embed.set_footer(text="Happy coding! 🚀")
    await ctx.send(embed=embed)

@bot.command(name='lock')
@commands.has_permissions(manage_channels=True)
async def lock_server(ctx):
    """
    Lock all channels in the server (excludes private channels)
    """
    try:
        locked_channels = []
        failed_channels = []

        for channel in ctx.guild.channels:
            # Skip voice channels, categories, and private channels
            if not isinstance(channel, discord.TextChannel):
                continue

            # Skip channels that are already private or bot can't access
            try:
                # Get the @everyone role
                everyone_role = ctx.guild.default_role

                # Check if channel is already locked or private
                overwrites = channel.overwrites_for(everyone_role)
                if overwrites.send_messages is False:
                    continue  # Already locked

                # Lock the channel
                await channel.set_permissions(everyone_role, send_messages=False, reason=f"Server lock by {ctx.author}")
                locked_channels.append(channel.name)

            except discord.Forbidden:
                failed_channels.append(channel.name)
            except Exception as e:
                failed_channels.append(f"{channel.name} (Error: {str(e)[:50]})")

        # Create response embed
        embed = discord.Embed(
            title="🔒 Server Lock Complete",
            color=discord.Color.red()
        )

        if locked_channels:
            embed.add_field(
                name=f"✅ Locked Channels ({len(locked_channels)})",
                value=", ".join(locked_channels[:10]) + ("..." if len(locked_channels) > 10 else ""),
                inline=False
            )

        if failed_channels:
            embed.add_field(
                name=f"❌ Failed to Lock ({len(failed_channels)})",
                value=", ".join(failed_channels[:5]) + ("..." if len(failed_channels) > 5 else ""),
                inline=False
            )

        if not locked_channels and not failed_channels:
            embed.description = "No channels needed to be locked."

        embed.set_footer(text=f"Executed by {ctx.author}")
        await ctx.send(embed=embed)

    except Exception as e:
        await ctx.send(f"❌ An error occurred while locking the server: {e}")

@bot.command(name='unlock')
@commands.has_permissions(manage_channels=True)
async def unlock_server(ctx):
    """
    Unlock all channels in the server (excludes private channels)
    """
    try:
        unlocked_channels = []
        failed_channels = []

        for channel in ctx.guild.channels:
            if not isinstance(channel, discord.TextChannel):
                continue

            try:
                everyone_role = ctx.guild.default_role
                overwrites = channel.overwrites_for(everyone_role)

                # Only attempt to unlock if it was previously locked for @everyone
                if overwrites.send_messages is False:
                    await channel.set_permissions(everyone_role, send_messages=True, reason=f"Server unlock by {ctx.author}")
                    unlocked_channels.append(channel.name)
                else:
                    # Channel was not locked for @everyone, so no action needed
                    pass

            except discord.Forbidden:
                failed_channels.append(channel.name)
            except Exception as e:
                failed_channels.append(f"{channel.name} (Error: {str(e)[:50]})")

        embed = discord.Embed(
            title="🔓 Server Unlock Complete",
            color=discord.Color.green()
        )

        if unlocked_channels:
            embed.add_field(
                name=f"✅ Unlocked Channels ({len(unlocked_channels)})",
                value=", ".join(unlocked_channels[:10]) + ("..." if len(unlocked_channels) > 10 else ""),
                inline=False
            )

        if failed_channels:
            embed.add_field(
                name=f"❌ Failed to Unlock ({len(failed_channels)})",
                value=", ".join(failed_channels[:5]) + ("..." if len(failed_channels) > 5 else ""),
                inline=False
            )

        if not unlocked_channels and not failed_channels:
            embed.description = "No channels needed to be unlocked."

        embed.set_footer(text=f"Executed by {ctx.author}")
        await ctx.send(embed=embed)

    except Exception as e:
        await ctx.send(f"❌ An error occurred while unlocking the server: {e}")


@bot.command(name='turnoff')
@is_owner()
async def turn_off_bot(ctx):
    """
    Turn off bot responses to mentions and "etrnl"
    """
    global bot_enabled
    bot_enabled = False
    await ctx.send("🤐 Bot responses are now OFF. I won't respond to mentions or 'etrnl' until you use !turnon")

@bot.command(name='turnon')
@is_owner()
async def turn_on_bot(ctx):
    """
    Turn on bot responses to mentions and "etrnl"
    """
    global bot_enabled
    bot_enabled = True
    await ctx.send("🔥 Bot responses are now ON! I'm back and ready to chat when mentioned or when someone says 'etrnl'!")

@bot.command(name='kick')
@commands.has_permissions(kick_members=True)
async def kick_user(ctx, member: discord.Member, *, reason="No reason provided"):
    """
    Kick a user from the server
    """
    try:
        await member.kick(reason=reason)
        await ctx.send(f"👢 {member.mention} has been kicked from the server. Reason: {reason}")
    except discord.Forbidden:
        await ctx.send("❌ I don't have permission to kick this user.")
    except Exception as e:
        await ctx.send(f"❌ An error occurred: {e}")

@bot.command(name='ban')
@commands.has_permissions(ban_members=True)
async def ban_user(ctx, member: discord.Member, *, reason="No reason provided"):
    """
    Ban a user from the server
    """
    try:
        await member.ban(reason=reason)
        await ctx.send(f"🔨 {member.mention} has been banned from the server. Reason: {reason}")
    except discord.Forbidden:
        await ctx.send("❌ I don't have permission to ban this user.")
    except Exception as e:
        await ctx.send(f"❌ An error occurred: {e}")

@bot.command(name='timeout')
@commands.has_permissions(moderate_members=True)
async def timeout_user(ctx, member: discord.Member, duration: int, *, reason="No reason provided"):
    """
    Timeout a user for a specified duration in minutes
    """
    try:
        timeout_duration = discord.utils.utcnow() + discord.timedelta(minutes=duration)
        await member.timeout(timeout_duration, reason=reason)
        await ctx.send(f"⏰ {member.mention} has been timed out for {duration} minutes. Reason: {reason}")
    except discord.Forbidden:
        await ctx.send("❌ I don't have permission to timeout this user.")
    except Exception as e:
        await ctx.send(f"❌ An error occurred: {e}")

@bot.command(name='controlpanel')
@is_owner()
async def control_panel(ctx):
    """
    Display the bot control panel with buttons
    """
    if ctx.author.id not in authorized_users:
        await ctx.send("❌ You're not authorized to access the control panel. Contact the bot owner for access.")
        return

    embed = discord.Embed(
        title="🎛️ Bot Control Panel",
        description="Use the buttons below to control the bot",
        color=discord.Color.purple()
    )
    embed.add_field(
        name="Current Status",
        value=f"**Responses:** {'🟢 ON' if bot_enabled else '🔴 OFF'}\n**Personality:** {current_personality.capitalize()}",
        inline=False
    )

    view1 = BotControlPanel()
    view2 = BotControlPanel2()

    await ctx.send(embed=embed, view=view1)
    await ctx.send("**Additional Controls:**", view=view2)

@bot.command(name='authorize')
@is_owner()
async def authorize_user(ctx, user: discord.Member):
    """
    Authorize a user to access the control panel (Bot owner only)
    """
    # Only the owner can authorize users



    if user.id in authorized_users:
        await ctx.send(f"✅ {user.mention} is already authorized.")
        return

    authorized_users.append(user.id)
    await ctx.send(f"🔑 {user.mention} has been authorized to use the control panel!")

@bot.command(name='unauthorize')
@is_owner()
async def unauthorize_user(ctx, user: discord.Member):
    """
    Remove authorization from a user (Authorized users only)
    """




    if user.id not in authorized_users:
        await ctx.send(f"❌ {user.mention} is not authorized.")
        return

    if user.id == ctx.author.id:
        await ctx.send("❌ You cannot remove your own authorization.")
        return

    authorized_users.remove(user.id)
    await ctx.send(f"🔒 {user.mention} has been removed from authorized users.")

@bot.command(name='authorized')
@is_owner()
async def list_authorized(ctx):
    """
    List all authorized users
    """
    if ctx.author.id not in authorized_users:
        await ctx.send("❌ Only authorized users can view the authorized list.")
        return

    if not authorized_users:
        await ctx.send("No users are currently authorized.")
        return

    embed = discord.Embed(
        title="🔑 Authorized Users",
        color=discord.Color.gold()
    )

    user_mentions = []
    for user_id in authorized_users:
        user = bot.get_user(user_id)
        if user:
            user_mentions.append(f"• {user.mention} ({user.name})")
        else:
            user_mentions.append(f"• Unknown User (ID: {user_id})")

    embed.description = "\n".join(user_mentions)
    await ctx.send(embed=embed)

@bot.command(name='cmds')
@is_owner()
async def commands_list(ctx):
    """
    List all available commands
    """
    embed = discord.Embed(
        title="Available Commands 🤖",
        description="Here are all the commands you can use:",
        color=discord.Color.green()
    )
    embed.add_field(
        name="Bot Commands",
        value="`!ping` - Check if I'm online and see my latency\n`!cmds` - Show this list of commands\n`!bothelp` - Show detailed help information",
        inline=False
    )
    embed.add_field(
        name="Personality Commands",
        value="`!sassy` - Make me sassy and witty\n`!disrespectful` - Make me blunt and unfiltered\n`!mean` - Make me harsh and critical\n`!corny` - Make me cheesy and wholesome\n`!horny` - Make me flirty and suggestive\n`!racist` - Make me edgy and provocative\n`!gay` - Make me fabulous and dramatic\n`!curse` - Make me swear like a sailor\n`!normal` - Back to friendly mode",
        inline=False
    )
    embed.add_field(
        name="Control Commands",
        value="`!turnoff` - Stop responding to mentions/etrnl\n`!turnon` - Start responding again\n`!controlpanel` - Open button control panel",
        inline=False
    )
    embed.add_field(
        name="Admin Commands",
        value="`!authorize @user` - Give control panel access\n`!unauthorize @user` - Remove access\n`!authorized` - List authorized users",
        inline=False
    )
    embed.add_field(
        name="Moderation Commands",
        value="`!kick @user [reason]` - Kick a user\n`!ban @user [reason]` - Ban a user\n`!timeout @user <minutes> [reason]` - Timeout a user\n`!lock` - Lock all server channels\n`!unlock` - Unlock all server channels",
        inline=False
    )
    embed.add_field(
        name="Image Commands",
        value="`!image <search>` - Search for images on the web\n`!randomimage` - Get a random image",
        inline=False
    )
    embed.add_field(
        name="Hate Speech Moderation",
        value="`!hatecheck <text>` - Check text for hate speech\n`!hatestats` - View moderation statistics",
        inline=False
    )
    embed.add_field(
        name="Utility Commands",
        value="`!nerd` - Get coding tips for your bot",
        inline=False
    )
    embed.add_field(
        name="Easy Mode Commands (Owner Only)",
        value="`!easy` - Open Easy Mode control panel\n`!easyadd @user` - Give Easy Mode access\n`!easyremove @user` - Remove Easy Mode access\n`!easylist` - List Easy Mode users",
        inline=False
    )
    embed.add_field(
        name="AI Features",
        value=f"Mention me (@{bot.user.display_name if bot.user else 'Bot'}) in any message and I'll respond with AI-generated replies!",
        inline=False
    )
    embed.set_footer(text="Powered by SambaNova Cloud Llama")

    await ctx.send(embed=embed)

@bot.command(name='easy')
async def easy_mode_command(ctx):
    """
    Open Easy Mode control panel (Easy Mode users only)
    """
    if ctx.author.id not in easy_mode_users:
        await ctx.send("❌ You don't have access to Easy Mode. Contact the bot owner for access.")
        return

    embed = discord.Embed(
        title="🚀 Easy Mode Control Panel",
        description="Welcome to Easy Mode! Use the buttons below to control the bot easily.",
        color=discord.Color.green()
    )
    embed.add_field(
        name="Current Status",
        value=f"**Bot Responses:** {'🟢 ON' if bot_enabled else '🔴 OFF'}\n**Personality:** {current_personality.capitalize()}\n**Easy Mode Users:** {len(easy_mode_users)}",
        inline=False
    )
    embed.add_field(
        name="What can you do?",
        value="• Turn bot on/off\n• Change personality modes\n• Check bot status\n• Test ping\n• Manage user access",
        inline=False
    )

    view1 = EasyModePanel()
    view2 = EasyModePanel2()
    view3 = EasyModeModeration()
    view4 = EasyModeUtility()
    view5 = EasyModeAccess()

    await ctx.send(embed=embed, view=view1)
    await ctx.send("**Additional Controls:**", view=view2)
    await ctx.send("**Moderation Commands:**", view=view3)
    await ctx.send("**Utility Commands:**", view=view4)
    await ctx.send("**Access Management:**", view=view5)

@bot.command(name='easyadd')
@is_owner()
async def add_easy_user(ctx, user: discord.Member):
    """
    Add a user to Easy Mode access (Bot owner only)
    """
    if user.id in easy_mode_users:
        await ctx.send(f"✅ {user.mention} already has Easy Mode access.")
        return

    easy_mode_users.append(user.id)
    await ctx.send(f"🚀 {user.mention} has been granted Easy Mode access!")

@bot.command(name='easyremove')
@is_owner()
async def remove_easy_user(ctx, user: discord.Member):
    """
    Remove a user from Easy Mode access (Bot owner only)
    """
    if user.id not in easy_mode_users:
        await ctx.send(f"❌ {user.mention} doesn't have Easy Mode access.")
        return

    if user.id == ctx.author.id:
        await ctx.send("❌ You cannot remove your own Easy Mode access.")
        return

    easy_mode_users.remove(user.id)
    await ctx.send(f"🔒 {user.mention} has been removed from Easy Mode access.")

@bot.command(name='easylist')
@is_owner()
async def list_easy_users(ctx):
    """
    List all Easy Mode users
    """
    if not easy_mode_users:
        await ctx.send("No users currently have Easy Mode access.")
        return

    embed = discord.Embed(
        title="🚀 Easy Mode Users",
        color=discord.Color.green()
    )

    user_mentions = []
    for user_id in easy_mode_users:
        user = bot.get_user(user_id)
        if user:
            user_mentions.append(f"• {user.mention} ({user.name})")
        else:
            user_mentions.append(f"• Unknown User (ID: {user_id})")

    embed.description = "\n".join(user_mentions)
    await ctx.send(embed=embed)

@bot.command(name='bothelp')
@is_owner()
async def help_command(ctx):
    """
    Custom help command
    """
    embed = discord.Embed(
        title="AI Bot Help 🤖",
        description="I'm an AI-powered Discord bot that responds when you mention me!",
        color=discord.Color.blue()
    )
    embed.add_field(
        name="How to use",
        value=f"Just mention me (@{bot.user.display_name if bot.user else 'Bot'}) in your message and I'll respond with an AI-generated reply!",
        inline=False
    )
    embed.add_field(
        name="Commands",
        value="`!ping` - Check if I'm online\n`!cmds` - List all commands\n`!bothelp` - Show this help message\n`!sassy` `!disrespectful` `!mean` `!corny` `!normal` - Personality modes\n`!turnoff` `!turnon` - Control bot responses\n`!controlpanel` - Open button interface\n`!authorize` `!unauthorize` `!authorized` - Manage access",
        inline=False
    )
    embed.set_footer(text="Powered by SambaNova Cloud Llama")

    await ctx.send(embed=embed)

# Add error handlers for missing permissions
@kick_user.error
async def kick_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You don't have permission to kick members.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("❌ Please mention a valid user to kick.")

@ban_user.error
async def ban_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You don't have permission to ban members.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("❌ Please mention a valid user to ban.")

@timeout_user.error
async def timeout_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You don't have permission to timeout members.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("❌ Please provide a valid user and duration in minutes.")

@lock_server.error
async def lock_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You don't have permission to manage channels.")

@unlock_server.error
async def unlock_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You don't have permission to manage channels.")

# Add global error handler for CheckFailure (fixes the @is_owner() errors)
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CheckFailure):
        await ctx.send("❌ You don't have permission to use this command.")
    elif isinstance(error, commands.CommandNotFound):
        pass  # Ignore command not found errors
    else:
        logger.error(f"Command error: {error}")
        await ctx.send("❌ An unexpected error occurred while executing the command.")


def main():
    """
    Main function to run the bot
    """
    try:
        # Run the bot
        bot.run(DISCORD_TOKEN)
    except discord.LoginFailure:
        logger.error("Invalid Discord token provided")
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")

if __name__ == "__main__":
    main()