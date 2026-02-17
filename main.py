import discord
import asyncio
from discord.ext import commands
from dotenv import load_dotenv
import os
import traceback
from datetime import datetime
from database import Database
from voice_management import PrivateVoice
from kick_command import KickCommand
from moderator_stats import ModeratorStats
# ============ КОНФИГУРАЦИЯ ============

# Загрузка токена
load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN') or 'MTQ1NTIyOTQyNzIyNjExNjMwOQ.GvUqpr.uMS4DUlSMTitiviN9tetWBIcCpDrMX3acqEdZw'

# Настройки интентов
intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.presences = True
intents.guilds = True
intents.messages = True
intents.voice_states = True
intents.bans = True
intents.reactions = True

# Создание бота
bot = commands.Bot(
    command_prefix='!',
    intents=intents,
    help_command=None
)

# Инициализация базы данных
bot.db = Database()

# ============ СПИСОК КОГОВ ============
COGS = [
    "user_commands",
    "logging_system",
    "applications",
    "admin_commands",
    "mute_commands",
    "vmute_commands",
    "warn_commands",
    "history_commands",
    "clear_commands",
    "voice_management",
    "kick_command",
    "embed_creator",
    "moderator_stats",
    "veh_command",
    "reports_command",
    "userwarn_command",
    "ban_command",
    "grole_command"
]


# ============ ЗАГРУЗКА КОГОВ ============
async def load_all_cogs():
    """Загрузка всех когов"""
    print('🔄 Загрузка когов...')

    loaded_count = 0
    error_count = 0

    for cog_name in COGS:
        try:
            await bot.load_extension(cog_name)
            print(f'✅ Загружен ког: {cog_name}')
            loaded_count += 1
        except commands.ExtensionNotFound:
            print(f'❌ Ког {cog_name} не найден (файл отсутствует)')
            error_count += 1
        except commands.ExtensionAlreadyLoaded:
            print(f'⚠️ Ког {cog_name} уже загружен')
            loaded_count += 1
        except Exception as e:
            print(f'❌ Ошибка загрузки {cog_name}: {type(e).__name__}: {e}')
            error_count += 1

    print(f'📊 Итог: {loaded_count} успешно, {error_count} с ошибками')


# ============ ЗАГРУЗКА УЧАСТНИКОВ В БД ============
async def load_members_to_db():
    """Загрузка всех участников в базу данных"""
    try:
        print("📥 Загрузка участников в базу данных...")

        for guild in bot.guilds:
            loaded = 0
            failed = 0

            async for member in guild.fetch_members(limit=None):
                try:
                    if not member.bot:
                        # Формируем имя пользователя правильно
                        username = str(member)  # Используем str() для правильного формата

                        success = bot.db.add_or_update_member(
                            user_id=member.id,
                            username=username,
                            display_name=member.display_name or member.name,
                            guild_id=guild.id
                        )

                        if success:
                            loaded += 1
                        else:
                            failed += 1
                            print(f"❌ Ошибка загрузки {member.name}: Не удалось добавить в БД")

                except Exception as e:
                    failed += 1
                    print(f"❌ Ошибка загрузки {member.name}: {e}")

            print(f"✅ Загружено участников в гильдию {guild.name}: {loaded}, ошибок: {failed}")

        total_members = bot.db.get_member_count()
        print(f"📊 Всего участников в базе: {total_members}")

    except Exception as e:
        print(f"❌ Ошибка загрузки участников: {e}")
        traceback.print_exc()



# ============ СОБЫТИЯ УЧАСТНИКОВ ============
@bot.event
async def on_member_join(member):
    """Когда участник присоединяется к серверу"""
    try:
        username = str(member)  # Правильный формат имени
        bot.db.add_or_update_member(
            user_id=member.id,
            username=username,
            display_name=member.display_name or member.name,
            guild_id=member.guild.id
        )
        print(f"✅ Участник присоединился: {username} (ID: {member.id})")
    except Exception as e:
        print(f"❌ Ошибка при добавлении участника: {e}")


@bot.event
async def on_member_remove(member):
    """Когда участник покидает сервер"""
    try:
        # Помечаем участника как неактивного
        bot.db.execute_query(
            "UPDATE members SET is_active = 0 WHERE user_id = ? AND guild_id = ?",
            (member.id, member.guild.id)
        )
        print(f"📤 Участник покинул: {member.name} (ID: {member.id})")
    except Exception as e:
        print(f"❌ Ошибка при обновлении участника: {e}")


@bot.event
async def on_member_update(before, after):
    """Когда обновляется информация об участнике"""
    if before.name != after.name or before.display_name != after.display_name:
        try:
            username = str(after)
            bot.db.add_or_update_member(
                user_id=after.id,
                username=username,
                display_name=after.display_name or after.name,
                guild_id=after.guild.id
            )
            print(f"✏️ Обновлены данные участника: {username} (ID: {after.id})")
        except Exception as e:
            print(f"❌ Ошибка обновления участника: {e}")


# ============ СОБЫТИЕ ГОТОВНОСТИ ============
@bot.event
async def on_ready():
    """Вызывается при готовности бота"""
    print(f'══════════════════════════════════')
    print(f'✅ Бот {bot.user} успешно запущен!')
    print(f'🆔 ID бота: {bot.user.id}')
    print(f'🏰 Серверов: {len(bot.guilds)}')
    print(f'══════════════════════════════════')

    try:
        # Загружаем всех участников в БД
        await load_members_to_db()

        # Статистика базы данных
        stats = bot.db.get_statistics()
        print(f'📊 Статистика БД:')
        print(f'   👥 Участников: {stats.get("total_members", 0)}')
        print(f'   ⚠️  Наказаний: {stats.get("total_punishments", 0)}')
        print(f'   🔴 Активных: {stats.get("active_punishments", 0)}')
        print(f'   📝 Варнов: {stats.get("total_warns", 0)}')

        # Устанавливаем статус
        await bot.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="сервер | /помощь"
            ),
            status=discord.Status.online
        )

        # Синхронизация слэш-команд
        await sync_commands()

    except Exception as e:
        print(f"❌ Ошибка в on_ready: {e}")
        traceback.print_exc()


async def sync_commands():
    """Синхронизация слэш-команд"""
    try:
        synced = await bot.tree.sync()
        print(f'✅ Синхронизировано {len(synced)} слэш-команд')

        # Показываем команды
        print('\n📋 Доступные команды:')
        for cmd in synced[:10]:  # Показываем только первые 10
            print(f'  /{cmd.name} - {cmd.description}')
        if len(synced) > 10:
            print(f'  ... и еще {len(synced) - 10} команд')

    except Exception as e:
        print(f'⚠️ Ошибка синхронизации: {e}')


# ============ БАЗОВЫЕ КОМАНДЫ ============
@bot.tree.command(name="пинг", description="Проверить работу бота")
async def ping_slash(interaction: discord.Interaction):
    """Проверка работы бота"""
    latency = round(bot.latency * 1000)
    await interaction.response.send_message(
        f'🏓 Pong! Задержка: {latency}мс',
        ephemeral=True
    )


@bot.tree.command(name="помощь", description="Показать все команды")
async def help_slash(interaction: discord.Interaction):
    """Помощь по командам"""
    embed = discord.Embed(
        title="📚 Команды бота",
        description="Доступные слэш-команды:",
        color=discord.Color.blue()
    )

    embed.add_field(name="🔇 Муты",
                    value="""```
/mute @пользователь время причина
/unmute @пользователь причина
/vmute @пользователь время причина  
/unvmute @пользователь причина
```""", inline=False)

    embed.add_field(name="⚠️ Варны",
                    value="""```
/warn @пользователь причина
/warns @пользователь
/removewarn ID_варна причина
/clearwarns @пользователь причина
```""", inline=False)

    embed.add_field(name="📜 История",
                    value="```\n/history @пользователь\n/punishmentinfo ID\n/searchpunishments запрос\n/topoffenders [лимит]\n```",
                    inline=False)

    embed.add_field(name="🧹 Очистка",
                    value="```\n/clear количество [пользователь]\n```", inline=False)

    embed.add_field(name="ℹ️ Информация",
                    value="""```
/пинг - Проверка работы
/помощь - Эта справка
/инфо [пользователь] - Информация
/статистика - Статистика сервера
```""", inline=False)

    embed.add_field(name="👑 Администрирование",
                    value="```\n/dbinfo - Информация о БД\n/cleanup дни - Очистка данных\n/optimizedb - Оптимизация БД\n```",
                    inline=False)

    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="инфо", description="Информация об участнике или сервере")
async def info_slash(interaction: discord.Interaction, пользователь: discord.Member = None):
    """Информация об участнике или сервере"""
    if пользователь:
        # Информация об участнике
        member_data = bot.db.get_member(пользователь.id)

        embed = discord.Embed(
            title=f"👤 {пользователь.name}",
            color=discord.Color.green()
        )

        if пользователь.avatar:
            embed.set_thumbnail(url=пользователь.avatar.url)

        embed.add_field(name="🆔 ID", value=f"`{пользователь.id}`", inline=True)
        embed.add_field(name="📅 Регистрация",
                        value=f"<t:{int(пользователь.created_at.timestamp())}:D>",
                        inline=True)
        embed.add_field(name="📅 На сервере",
                        value=f"<t:{int(пользователь.joined_at.timestamp())}:D>",
                        inline=True)

        if member_data:
            # Получаем варны и наказания
            warns = bot.db.get_active_warns_count(пользователь.id, interaction.guild.id)
            punishments = bot.db.get_punishment_history(пользователь.id, limit=5, guild_id=interaction.guild.id)

            embed.add_field(name="📊 Статистика",
                            value=f"Варнов: {warns}/3\nВсего наказаний: {len(punishments)}",
                            inline=True)

        roles = [role.mention for role in пользователь.roles[1:]]
        if roles:
            embed.add_field(name="🎭 Роли", value=", ".join(roles[:5]), inline=False)

        await interaction.response.send_message(embed=embed)
    else:
        # Информация о сервере
        guild = interaction.guild
        embed = discord.Embed(
            title=f"🏰 {guild.name}",
            color=discord.Color.green()
        )

        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        embed.add_field(name="👑 Владелец", value=guild.owner.mention, inline=True)
        embed.add_field(name="👥 Участников", value=guild.member_count, inline=True)
        embed.add_field(name="📁 Каналов", value=len(guild.channels), inline=True)
        embed.add_field(name="🎭 Ролей", value=len(guild.roles), inline=True)
        embed.add_field(name="📅 Создан",
                        value=f"<t:{int(guild.created_at.timestamp())}:D>",
                        inline=True)
        embed.add_field(name="🆔 ID", value=f"`{guild.id}`", inline=True)

        await interaction.response.send_message(embed=embed)


@bot.tree.command(name="статистика", description="Статистика сервера и бота")
async def statistics_slash(interaction: discord.Interaction):
    """Статистика сервера"""
    stats = bot.db.get_statistics(interaction.guild.id)

    embed = discord.Embed(
        title="📊 Статистика сервера",
        color=discord.Color.purple(),
        timestamp=datetime.utcnow()
    )

    embed.add_field(name="👥 Участники",
                    value=f"""Всего: {stats.get('total_members', 0)}""",
                    inline=True)

    embed.add_field(name="⚖️ Наказания",
                    value=f"""Всего: {stats.get('total_punishments', 0)}
Активных: {stats.get('active_punishments', 0)}
Варнов: {stats.get('total_warns', 0)}""",
                    inline=True)

    embed.add_field(name="📝 Заявки",
                    value=f"""Всего: {stats.get('total_applications', 0)}
Ожидают: {stats.get('pending_applications', 0)}""",
                    inline=True)

    embed.add_field(name="🤖 Бот",
                    value=f"""Задержка: {round(bot.latency * 1000)}мс
Серверов: {len(bot.guilds)}
Команд: {len(bot.tree.get_commands())}""",
                    inline=True)

    embed.set_footer(text=f"Сервер: {interaction.guild.name}")

    await interaction.response.send_message(embed=embed)


# ============ ПРЕФИКСНЫЕ КОМАНДЫ ============
@bot.command(name="пинг")
async def ping_prefix(ctx):
    """Проверка работы бота (префикс)"""
    latency = round(bot.latency * 1000)
    await ctx.send(f'🏓 Pong! Задержка: {latency}мс')


# ============ ОБРАБОТКА ОШИБОК ============
@bot.event
async def on_command_error(ctx, error):
    """Обработка ошибок команд"""
    if isinstance(error, commands.CommandNotFound):
        return
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ У вас недостаточно прав для выполнения этой команды!", ephemeral=True)
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(
            f"❌ Недостаточно аргументов! Используйте: `{ctx.prefix}{ctx.command.name} {ctx.command.signature}`",
            ephemeral=True)
    else:
        print(f"❌ Ошибка команды {ctx.command}: {error}")
        traceback.print_exc()


# ============ ЗАПУСК БОТА ============
async def main():
    """Основная функция запуска"""
    print('🚀 Запуск бота...')
    print(f'🔑 Токен: {TOKEN[:20]}...')

    # Загружаем коги
    await load_all_cogs()

    # Запускаем бота
    async with bot:
        try:
            await bot.start(TOKEN)
        except discord.errors.PrivilegedIntentsRequired:
            print('\n' + '=' * 50)
            print('❌ ОШИБКА: PRIVILEGED INTENTS НЕ ВКЛЮЧЕНЫ!')
            print('=' * 50)
            print('\n1. Перейдите: https://discord.com/developers/applications/')
            print('2. Выберите вашего бота')
            print('3. В меню слева нажмите "Bot"')
            print('4. Прокрутите до "Privileged Gateway Intents"')
            print('5. ВКЛЮЧИТЕ ВСЕ ТРИ ПЕРЕКЛЮЧАТЕЛЯ:')
            print('   - ✅ PRESENCE INTENT')
            print('   - ✅ SERVER MEMBERS INTENT')
            print('   - ✅ MESSAGE CONTENT INTENT')
            print('6. Нажмите "Save Changes"')
            print('7. Подождите 2 минуты и перезапустите бота')
            print('=' * 50)
        except discord.errors.LoginFailure:
            print('\n❌ Ошибка аутентификации: Неверный токен!')
        except KeyboardInterrupt:
            print('\n🛑 Бот остановлен пользователем')
        except Exception as e:
            print(f'\n❌ Критическая ошибка: {type(e).__name__}: {e}')
            traceback.print_exc()


# ============ ТОЧКА ВХОДА ============
if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print('\n🛑 Программа остановлена')
    except Exception as e:
        print(f'\n❌ Неизвестная ошибка: {type(e).__name__}: {e}')
        traceback.print_exc()