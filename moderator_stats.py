import discord
from discord.ext import commands, tasks
from datetime import datetime, timedelta, date
from config import *
import traceback
import asyncio
from typing import Dict, List, Tuple
from collections import defaultdict


class ModeratorStats(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        # Временное хранилище для активных сессий
        self.voice_sessions: Dict[int, Dict[int, datetime]] = {}  # {guild_id: {user_id: join_time}}
        self.text_activity_buffer: Dict[int, Dict[int, List[datetime]]] = {}  # {guild_id: {user_id: [message_times]}}

        # Создаем таблицы если их нет
        self.create_tables()

        # Запускаем задачи
        self.save_buffer_task.start()
        self.update_online_stats.start()

    def create_tables(self):
        """Создание таблиц для статистики"""
        try:
            # Таблица голосовой активности
            self.db.execute_query("""
                CREATE TABLE IF NOT EXISTS voice_activity (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id BIGINT NOT NULL,
                    user_id BIGINT NOT NULL,
                    date DATE NOT NULL,
                    seconds INTEGER DEFAULT 0,
                    UNIQUE(guild_id, user_id, date)
                )
            """)

            # Таблица текстовой активности
            self.db.execute_query("""
                CREATE TABLE IF NOT EXISTS text_activity (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id BIGINT NOT NULL,
                    user_id BIGINT NOT NULL,
                    date DATE NOT NULL,
                    message_count INTEGER DEFAULT 0,
                    UNIQUE(guild_id, user_id, date)
                )
            """)

            print("✅ Таблицы статистики созданы/проверены")

        except Exception as e:
            print(f"❌ Ошибка создания таблиц: {e}")

    def is_moderator(self, user):
        """Проверка прав модератора"""
        if not hasattr(user, 'roles'):
            return False
        user_roles = [role.id for role in user.roles]
        return any(role in MODERATOR_ROLES + ADMIN_ROLES for role in user_roles)

    @tasks.loop(minutes=1)
    async def update_online_stats(self):
        """Обновление онлайн статистики каждую минуту"""
        try:
            now = datetime.now()
            today = date.today().isoformat()

            # Обрабатываем активные голосовые сессии
            for guild_id, sessions in list(self.voice_sessions.items()):
                guild = self.bot.get_guild(guild_id)
                if not guild:
                    continue

                for user_id, join_time in list(sessions.items()):
                    try:
                        member = await guild.fetch_member(user_id)
                        if member and member.voice and member.voice.channel:
                            # Пользователь все еще в голосовом канале
                            if member.voice.channel.id in VOICE_ACTIVITY_CHANNELS:
                                # Обновляем время в сессии
                                session_duration = int((now - join_time).total_seconds())

                                # Сохраняем каждую минуту в БД
                                query = """
                                    INSERT INTO voice_activity (guild_id, user_id, date, seconds)
                                    VALUES (?, ?, ?, ?)
                                    ON CONFLICT(guild_id, user_id, date) 
                                    DO UPDATE SET seconds = seconds + ?
                                """
                                self.db.execute_query(query, (guild_id, user_id, today, 60, 60))

                                # Обновляем время входа
                                self.voice_sessions[guild_id][user_id] = now
                            else:
                                # Пользователь перешел в канал не для отслеживания
                                if user_id in self.voice_sessions[guild_id]:
                                    del self.voice_sessions[guild_id][user_id]
                        else:
                            # Пользователь вышел из голосового канала
                            if user_id in self.voice_sessions[guild_id]:
                                del self.voice_sessions[guild_id][user_id]
                    except:
                        # Если пользователь не найден, удаляем из сессий
                        if guild_id in self.voice_sessions and user_id in self.voice_sessions[guild_id]:
                            del self.voice_sessions[guild_id][user_id]

                # Удаляем пустые гильдии
                if not self.voice_sessions[guild_id]:
                    del self.voice_sessions[guild_id]

        except Exception as e:
            print(f"❌ Ошибка обновления онлайн статистики: {e}")

    @tasks.loop(minutes=5)
    async def save_buffer_task(self):
        """Периодическое сохранение буфера в БД"""
        try:
            today = date.today().isoformat()
            now = datetime.now()

            # Сохраняем текстовую активность
            for guild_id, users_data in list(self.text_activity_buffer.items()):
                for user_id, messages in list(users_data.items()):
                    if messages:
                        today_messages = [m for m in messages if m.date() == date.today()]
                        message_count = len(today_messages)

                        if message_count > 0:
                            query = """
                                INSERT INTO text_activity (guild_id, user_id, date, message_count)
                                VALUES (?, ?, ?, ?)
                                ON CONFLICT(guild_id, user_id, date) 
                                DO UPDATE SET message_count = message_count + ?
                            """
                            self.db.execute_query(query, (guild_id, user_id, today, message_count, message_count))

                            # Очищаем обработанные сообщения
                            self.text_activity_buffer[guild_id][user_id] = [m for m in messages if
                                                                            m.date() != date.today()]

                            # Удаляем пустые списки
                            if not self.text_activity_buffer[guild_id][user_id]:
                                del self.text_activity_buffer[guild_id][user_id]

                # Удаляем пустые гильдии
                if not self.text_activity_buffer[guild_id]:
                    del self.text_activity_buffer[guild_id]

        except Exception as e:
            print(f"❌ Ошибка сохранения буфера: {e}")

    @commands.Cog.listener()
    async def on_message(self, message):
        """Отслеживание активности в текстовых каналах"""
        try:
            if message.author.bot or not message.guild:
                return

            if self.is_moderator(message.author):
                guild_id = message.guild.id
                user_id = message.author.id

                if guild_id not in self.text_activity_buffer:
                    self.text_activity_buffer[guild_id] = {}

                if user_id not in self.text_activity_buffer[guild_id]:
                    self.text_activity_buffer[guild_id][user_id] = []

                # Добавляем время сообщения
                self.text_activity_buffer[guild_id][user_id].append(datetime.now())

        except Exception as e:
            print(f"❌ Ошибка отслеживания сообщения: {e}")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        """Отслеживание активности в голосовых каналах"""
        try:
            if member.bot:
                return

            if not self.is_moderator(member):
                return

            guild_id = member.guild.id
            user_id = member.id

            # Вход в голосовой канал для отслеживания
            if not before.channel and after.channel:
                if after.channel.id in VOICE_ACTIVITY_CHANNELS:
                    if guild_id not in self.voice_sessions:
                        self.voice_sessions[guild_id] = {}
                    self.voice_sessions[guild_id][user_id] = datetime.now()
                    print(f"🎤 {member.name} вошел в голосовой канал {after.channel.name}")

            # Переход между каналами
            elif before.channel and after.channel:
                # Был в отслеживаемом, перешел в другой
                if before.channel.id in VOICE_ACTIVITY_CHANNELS and after.channel.id not in VOICE_ACTIVITY_CHANNELS:
                    if guild_id in self.voice_sessions and user_id in self.voice_sessions[guild_id]:
                        join_time = self.voice_sessions[guild_id].pop(user_id)
                        self.save_voice_session(guild_id, user_id, join_time, datetime.now())
                        print(f"🎤 {member.name} вышел из отслеживаемого канала")

                # Был не в отслеживаемом, перешел в отслеживаемый
                elif before.channel.id not in VOICE_ACTIVITY_CHANNELS and after.channel.id in VOICE_ACTIVITY_CHANNELS:
                    if guild_id not in self.voice_sessions:
                        self.voice_sessions[guild_id] = {}
                    self.voice_sessions[guild_id][user_id] = datetime.now()
                    print(f"🎤 {member.name} вошел в отслеживаемый канал")

            # Выход из голосового канала
            elif before.channel and not after.channel:
                if before.channel.id in VOICE_ACTIVITY_CHANNELS:
                    if guild_id in self.voice_sessions and user_id in self.voice_sessions[guild_id]:
                        join_time = self.voice_sessions[guild_id].pop(user_id)
                        self.save_voice_session(guild_id, user_id, join_time, datetime.now())
                        print(f"🎤 {member.name} вышел из голосового канала")

        except Exception as e:
            print(f"❌ Ошибка отслеживания голосовой активности: {e}")
            traceback.print_exc()

    def save_voice_session(self, guild_id, user_id, join_time, leave_time):
        """Сохранение сессии голосовой активности"""
        try:
            if join_time.date() == date.today():
                session_duration = int((leave_time - join_time).total_seconds())
                today = date.today().isoformat()

                query = """
                    INSERT INTO voice_activity (guild_id, user_id, date, seconds)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(guild_id, user_id, date) 
                    DO UPDATE SET seconds = seconds + ?
                """
                self.db.execute_query(query, (guild_id, user_id, today, session_duration, session_duration))
                print(f"💾 Сохранена сессия: {user_id} - {session_duration} сек")
        except Exception as e:
            print(f"❌ Ошибка сохранения сессии: {e}")

    def format_duration(self, seconds):
        """Форматирование длительности в читаемый вид"""
        if seconds < 60:
            return f"{seconds} сек"
        elif seconds < 3600:
            minutes = seconds // 60
            seconds = seconds % 60
            return f"{minutes} мин {seconds} сек"
        else:
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            return f"{hours} час {minutes} мин"

    async def get_today_stats(self, user_id, guild_id) -> Dict:
        """Получение статистики за сегодня из БД"""
        try:
            today = date.today().isoformat()
            stats = {
                "voice_seconds": 0,
                "message_count": 0,
                "punishments": defaultdict(int),
                "apps_approved": 0,
                "apps_rejected": 0
            }

            # Голосовая активность
            voice_query = """
                SELECT seconds FROM voice_activity 
                WHERE guild_id = ? AND user_id = ? AND date = ?
            """
            voice_result = self.db.execute_query(voice_query, (guild_id, user_id, today))
            if voice_result and len(voice_result) > 0:
                stats["voice_seconds"] = voice_result[0].get("seconds", 0)

            # Текстовая активность
            text_query = """
                SELECT message_count FROM text_activity 
                WHERE guild_id = ? AND user_id = ? AND date = ?
            """
            text_result = self.db.execute_query(text_query, (guild_id, user_id, today))
            if text_result and len(text_result) > 0:
                stats["message_count"] = text_result[0].get("message_count", 0)

            return stats

        except Exception as e:
            print(f"❌ Ошибка получения статистики: {e}")
            traceback.print_exc()
            return {
                "voice_seconds": 0,
                "message_count": 0,
                "punishments": defaultdict(int),
                "apps_approved": 0,
                "apps_rejected": 0
            }

    @commands.hybrid_command(
        name="act",
        description="Статистика активности модератора за сегодня"
    )
    @discord.app_commands.describe(
        модератор="Модератор для просмотра статистики (по умолчанию - вы)"
    )
    async def moderator_activity(self, ctx, модератор: discord.Member = None):
        """Статистика активности модератора за сегодня"""
        # Проверка прав
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="У вас нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Если модератор не указан, показываем статистику автора
        if not модератор:
            модератор = ctx.author

        # Проверяем, что целевой пользователь тоже модератор
        if not self.is_moderator(модератор) and ctx.author.id != модератор.id:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Вы можете посмотреть статистику только для модераторов",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        try:
            # Получаем статистику за сегодня из БД
            stats = await self.get_today_stats(модератор.id, ctx.guild.id)

            # Добавляем текущую активную сессию голоса
            if (ctx.guild.id in self.voice_sessions and
                    модератор.id in self.voice_sessions[ctx.guild.id]):
                join_time = self.voice_sessions[ctx.guild.id][модератор.id]
                if join_time.date() == date.today():
                    current_session = int((datetime.now() - join_time).total_seconds())
                    stats["voice_seconds"] += current_session
                    print(f"➕ Добавлена текущая сессия: {current_session} сек")

            # Добавляем сообщения из буфера
            if (ctx.guild.id in self.text_activity_buffer and
                    модератор.id in self.text_activity_buffer[ctx.guild.id]):
                today_messages = [
                    m for m in self.text_activity_buffer[ctx.guild.id][модератор.id]
                    if m.date() == date.today()
                ]
                stats["message_count"] += len(today_messages)

            # Создаем embed
            today_str = date.today().strftime('%d.%m.%Y')

            embed = discord.Embed(
                title=f"📊 АКТИВНОСТЬ МОДЕРАТОРА",
                description=f"Статистика за **{today_str}**",
                color=COLORS["INFO"]
            )

            # Информация о модераторе
            embed.set_author(name=модератор.display_name, icon_url=модератор.display_avatar.url)

            # Статистика онлайн
            voice_time = stats["voice_seconds"]
            text_count = stats["message_count"]

            online_stats = f"**🎤 Голос:** {self.format_duration(voice_time)}\n"
            online_stats += f"**💬 Сообщений:** {text_count}\n"

            if voice_time > 0:
                messages_per_hour = (text_count / (voice_time / 3600)) if voice_time > 0 else 0
                online_stats += f"**📊 Сообщений/час:** {messages_per_hour:.1f}\n"

            # Прогресс дня
            now = datetime.now()
            day_start = datetime.combine(date.today(), datetime.min.time())
            day_progress = (now - day_start).total_seconds() / 86400 * 100
            progress_emoji = "🟢" if day_progress > 75 else "🟡" if day_progress > 50 else "🟠" if day_progress > 25 else "🔴"
            online_stats += f"**{progress_emoji} Прогресс дня:** {day_progress:.1f}%"

            embed.add_field(name="🕐 ОНЛАЙН", value=online_stats, inline=False)

            # Текущий статус в голосовом канале
            current_status = ""
            if ctx.guild.id in self.voice_sessions and модератор.id in self.voice_sessions[ctx.guild.id]:
                join_time = self.voice_sessions[ctx.guild.id][модератор.id]
                current_duration = int((datetime.now() - join_time).total_seconds())
                current_status = f"**🎧 В голосовом:** {self.format_duration(current_duration)}"
            else:
                current_status = "**🎧 Не в голосовом канале**"

            embed.add_field(name="🎧 ТЕКУЩИЙ СТАТУС", value=current_status, inline=False)

            embed.set_footer(text=f"ID: {модератор.id} | Данные обновляются в реальном времени")
            embed.timestamp = datetime.now()

            await ctx.send(embed=embed)

            # Отладочная информация
            print(f"📊 Статистика для {модератор.name}:")
            print(f"  Голос: {voice_time} сек ({self.format_duration(voice_time)})")
            print(f"  Сообщений: {text_count}")
            print(
                f"  В голосовом сейчас: {ctx.guild.id in self.voice_sessions and модератор.id in self.voice_sessions[ctx.guild.id]}")

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)}",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            traceback.print_exc()

    @commands.hybrid_command(
        name="voicecheck",
        description="Проверка отслеживания голосовых каналов"
    )
    async def voice_check(self, ctx):
        """Проверка отслеживания голосовых каналов"""
        embed = discord.Embed(
            title="🎧 ПРОВЕРКА ОТСЛЕЖИВАНИЯ ГОЛОСА",
            color=COLORS["INFO"]
        )

        # Текущие сессии
        if ctx.guild.id in self.voice_sessions:
            active_sessions = len(self.voice_sessions[ctx.guild.id])
            sessions_text = f"**Активных сессий:** {active_sessions}\n"

            for user_id, join_time in self.voice_sessions[ctx.guild.id].items():
                try:
                    member = await ctx.guild.fetch_member(user_id)
                    duration = int((datetime.now() - join_time).total_seconds())
                    sessions_text += f"• {member.mention}: {self.format_duration(duration)}\n"
                except:
                    sessions_text += f"• ID {user_id}: {self.format_duration(int((datetime.now() - join_time).total_seconds()))}\n"
        else:
            sessions_text = "Нет активных сессий"

        embed.add_field(name="📊 АКТИВНЫЕ СЕССИИ", value=sessions_text, inline=False)

        # Каналы для отслеживания
        channels_text = ""
        for channel_id in VOICE_ACTIVITY_CHANNELS:
            channel = ctx.guild.get_channel(channel_id)
            if channel:
                channels_text += f"• {channel.mention} ({channel.name})\n"
            else:
                channels_text += f"• ID {channel_id} (канал не найден)\n"

        embed.add_field(name="🎯 ОТСЛЕЖИВАЕМЫЕ КАНАЛЫ", value=channels_text or "Каналы не настроены", inline=False)

        # Текущие пользователи в отслеживаемых каналах
        current_users = []
        for channel_id in VOICE_ACTIVITY_CHANNELS:
            channel = ctx.guild.get_channel(channel_id)
            if channel and hasattr(channel, 'members'):
                for member in channel.members:
                    if not member.bot and self.is_moderator(member):
                        current_users.append(f"• {member.mention} в {channel.mention}")

        embed.add_field(name="👥 СЕЙЧАС В КАНАЛАХ",
                        value="\n".join(current_users) if current_users else "Нет модераторов в отслеживаемых каналах",
                        inline=False)

        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="debugstats",
        description="Отладочная информация о статистике"
    )
    async def debug_stats(self, ctx, пользователь: discord.Member = None):
        """Отладочная информация о статистике"""
        if not self.is_moderator(ctx.author):
            await ctx.send("❌ Нет прав", ephemeral=True)
            return

        target = пользователь or ctx.author

        # Данные из БД
        today = date.today().isoformat()

        voice_query = """
            SELECT * FROM voice_activity 
            WHERE guild_id = ? AND user_id = ? AND date = ?
        """
        voice_result = self.db.execute_query(voice_query, (ctx.guild.id, target.id, today))

        text_query = """
            SELECT * FROM text_activity 
            WHERE guild_id = ? AND user_id = ? AND date = ?
        """
        text_result = self.db.execute_query(text_query, (ctx.guild.id, target.id, today))

        embed = discord.Embed(
            title=f"🐛 ОТЛАДКА СТАТИСТИКИ: {target.name}",
            color=COLORS["INFO"]
        )

        # Голосовая активность
        voice_text = f"**Из БД:**\n"
        if voice_result and len(voice_result) > 0:
            for row in voice_result:
                voice_text += f"• {row.get('seconds', 0)} сек\n"
        else:
            voice_text += "Нет данных\n"

        # Активная сессия
        if ctx.guild.id in self.voice_sessions and target.id in self.voice_sessions[ctx.guild.id]:
            join_time = self.voice_sessions[ctx.guild.id][target.id]
            duration = int((datetime.now() - join_time).total_seconds())
            voice_text += f"\n**Активная сессия:**\n"
            voice_text += f"• Начало: {join_time.strftime('%H:%M:%S')}\n"
            voice_text += f"• Длительность: {duration} сек\n"
        else:
            voice_text += f"\n**Активная сессия:** Нет\n"

        embed.add_field(name="🎤 ГОЛОСОВАЯ АКТИВНОСТЬ", value=voice_text, inline=False)

        # Текстовая активность
        text_text = f"**Из БД:**\n"
        if text_result and len(text_result) > 0:
            for row in text_result:
                text_text += f"• {row.get('message_count', 0)} сообщений\n"
        else:
            text_text += "Нет данных\n"

        # Сообщения в буфере
        if ctx.guild.id in self.text_activity_buffer and target.id in self.text_activity_buffer[ctx.guild.id]:
            messages = self.text_activity_buffer[ctx.guild.id][target.id]
            today_messages = [m for m in messages if m.date() == date.today()]
            text_text += f"\n**В буфере:** {len(today_messages)} сообщений сегодня\n"
            if today_messages:
                text_text += f"• Последнее: {today_messages[-1].strftime('%H:%M:%S')}\n"
        else:
            text_text += f"\n**В буфере:** Нет сообщений\n"

        embed.add_field(name="💬 ТЕКСТОВАЯ АКТИВНОСТЬ", value=text_text, inline=False)

        # Статус пользователя
        status_text = f"**В голосовом:** {'Да' if target.voice and target.voice.channel else 'Нет'}\n"
        if target.voice and target.voice.channel:
            status_text += f"• Канал: {target.voice.channel.name}\n"
            status_text += f"• ID канала: {target.voice.channel.id}\n"
            status_text += f"• Отслеживается: {'Да' if target.voice.channel.id in VOICE_ACTIVITY_CHANNELS else 'Нет'}\n"

        embed.add_field(name="👤 СТАТУС ПОЛЬЗОВАТЕЛЯ", value=status_text, inline=False)

        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(ModeratorStats(bot))