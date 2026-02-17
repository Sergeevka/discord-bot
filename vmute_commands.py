import discord
from discord.ext import commands, tasks
from datetime import datetime, timedelta
from config import *
import traceback
import asyncio


class VmuteCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.check_expired_vmutes.start()

    def cog_unload(self):
        """Остановка таска при выгрузке кога"""
        self.check_expired_vmutes.cancel()

    def get_moscow_time(self):
        """Получение текущего времени в МСК"""
        utc_time = datetime.utcnow()
        # МСК = UTC+3
        moscow_time = utc_time + timedelta(hours=3)
        return moscow_time

    def format_moscow_time(self, dt):
        """Форматирование времени в МСК"""
        moscow_dt = dt + timedelta(hours=3) if dt.tzinfo is None else dt
        return f"<t:{int(moscow_dt.timestamp())}:F> (<t:{int(moscow_dt.timestamp())}:R>)"

    def is_moderator(self, user):
        """Проверка, является ли пользователь модератором"""
        if not hasattr(user, 'roles'):
            return False
        user_roles = [role.id for role in user.roles]
        return any(role in MODERATOR_ROLES + ADMIN_ROLES for role in user_roles)

    def parse_time(self, time_str):
        """Парсинг времени из строки"""
        try:
            if time_str[-1] in TIME_UNITS:
                num = int(time_str[:-1])
                return num * TIME_UNITS[time_str[-1]]
            else:
                return int(time_str) * 60  # По умолчанию минуты
        except:
            return None

    def format_time(self, seconds):
        """Форматирование времени"""
        if seconds >= 86400:
            days = seconds // 86400
            hours = (seconds % 86400) // 3600
            if hours > 0:
                return f"{days} дн. {hours} ч."
            return f"{days} дн."
        elif seconds >= 3600:
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            if minutes > 0:
                return f"{hours} ч. {minutes} мин."
            return f"{hours} ч."
        elif seconds >= 60:
            return f"{seconds // 60} мин."
        else:
            return f"{seconds} сек."

    def check_command_channel(self, ctx):
        """Проверка что команда в правильном канале"""
        return ctx.channel.id in COMMAND_CHANNELS or ctx.channel.id == APPLICATION_CHANNEL

    @tasks.loop(minutes=1)
    async def check_expired_vmutes(self):
        """Проверка и снятие истекших голосовых мутов"""
        try:
            current_time = self.get_moscow_time().strftime('%Y-%m-%d %H:%M:%S')

            # Получаем истекшие голосовые муты
            for guild in self.bot.guilds:
                guild_id = guild.id

                expired_vmutes = self.db.execute_query(
                    '''SELECT * FROM punishments 
                       WHERE guild_id = ? 
                       AND punishment_type = 'voice_mute'
                       AND is_active = 1 
                       AND expires_at IS NOT NULL 
                       AND expires_at < ?''',
                    (guild_id, current_time)
                )

                for vmute in expired_vmutes:
                    try:
                        user_id = vmute['user_id']
                        member = guild.get_member(user_id)

                        if member:
                            # Получаем роль голосового мута
                            voice_muted_role = guild.get_role(VOICE_MUTED_ROLE_ID)
                            if voice_muted_role and voice_muted_role in member.roles:
                                # Снимаем роль
                                await member.remove_roles(voice_muted_role)

                                # Деактивируем в БД
                                self.db.deactivate_punishment(vmute['id'])

                                # Отправляем уведомление в ЛС
                                try:
                                    embed = discord.Embed(
                                        title="🔊 ВОЙС МУТ ИСТЕК",
                                        description=f"На сервере **{guild.name}** ваш голосовой мут автоматически снят",
                                        color=COLORS["SUCCESS"]
                                    )
                                    embed.add_field(name="Тип", value="Голосовой мут")
                                    embed.add_field(name="ID наказания", value=f"#{vmute['id']}")
                                    await member.send(embed=embed)
                                except:
                                    pass

                                # Отправляем лог
                                try:
                                    log_channel = guild.get_channel(LOG_CHANNELS["MODERATION"])
                                    if log_channel:
                                        embed = discord.Embed(
                                            title="📝 ЛОГ: ВОЙС МУТ ИСТЕК",
                                            description=f"Голосовой мут пользователя {member.mention} истек и был автоматически снят",
                                            color=COLORS["INFO"],
                                            timestamp=self.get_moscow_time()
                                        )
                                        embed.add_field(name="Пользователь", value=f"{member.mention} ({member.id})")
                                        embed.add_field(name="ID наказания", value=f"#{vmute['id']}")
                                        await log_channel.send(embed=embed)
                                except:
                                    pass

                                print(f"✅ Автоматически снят голосовой мут с {member.name} (ID: {vmute['id']})")

                    except Exception as e:
                        print(f"❌ Ошибка при снятии истекшего войс мута: {e}")
                        continue

        except Exception as e:
            print(f"❌ Ошибка в check_expired_vmutes: {e}")

    @check_expired_vmutes.before_loop
    async def before_check_expired_vmutes(self):
        """Ожидание готовности бота перед запуском таска"""
        await self.bot.wait_until_ready()

    @commands.hybrid_command(name="vmute", description="Замутить пользователя в голосовых каналах")
    async def vmute(self, ctx, member: discord.Member, time: str, *, reason: str = "Не указана"):
        """Замутить пользователя в голосовых каналах"""
        # Проверка прав
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Проверка канала
        if not self.check_command_channel(ctx):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Эту команду можно использовать только в разрешенных каналах",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Парсинг времени
        seconds = self.parse_time(time)
        if not seconds:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Неверный формат времени. Примеры: `1h`, `30m`, `2d`",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=False)
            return

        try:
            # Получаем роль для голосового мута
            voice_muted_role = ctx.guild.get_role(VOICE_MUTED_ROLE_ID)
            if not voice_muted_role:
                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description="Роль для голосового мута не найдена. Настройте VOICE_MUTED_ROLE_ID в config.py",
                    color=COLORS["ERROR"]
                )
                await ctx.send(embed=embed, ephemeral=False)
                return

            # Выдаем роль голосового мута
            await member.add_roles(voice_muted_role)

            # Сохраняем в БД
            punishment_id = self.db.add_punishment(
                user_id=member.id,
                username=f"{member.name}#{member.discriminator}",
                moderator_id=ctx.author.id,
                moderator_name=f"{ctx.author.name}#{ctx.author.discriminator}",
                punishment_type="voice_mute",
                reason=reason,
                duration_seconds=seconds,
                guild_id=ctx.guild.id
            )

            mute_until = datetime.utcnow() + timedelta(seconds=seconds)
            moscow_time = self.get_moscow_time()

            # Создаем ембед для всех
            embed = discord.Embed(
                title="🔇 ВОЙС МУТ",
                description=f"Пользователь {member.mention} был замучен в голосовых каналах",
                color=COLORS["MUTE"],
                timestamp=moscow_time
            )
            embed.set_thumbnail(url=member.display_avatar.url)

            embed.add_field(name="👤 Пользователь",
                            value=f"{member.mention}\n`{member.name}#{member.discriminator}`",
                            inline=True)
            embed.add_field(name="🆔 ID", value=f"`{member.id}`", inline=True)
            embed.add_field(name="🛡️ Модератор", value=ctx.author.mention, inline=True)
            embed.add_field(name="⏱️ Срок", value=self.format_time(seconds), inline=True)
            embed.add_field(name="📝 Причина", value=reason, inline=False)
            embed.add_field(name="🔓 До", value=self.format_moscow_time(mute_until), inline=True)
            embed.set_footer(text=f"ID наказания: #{punishment_id} • МСК время")

            # Отправляем сообщение
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed)
            else:
                await ctx.send(embed=embed)

            # Уведомление пользователю в ЛС
            try:
                dm_embed = discord.Embed(
                    title="🔇 ВЫ ПОЛУЧИЛИ ВОЙС МУТ",
                    description=f"На сервере **{ctx.guild.name}** вы были замучены в голосовых каналах",
                    color=COLORS["MUTE"]
                )
                dm_embed.add_field(name="Срок", value=self.format_time(seconds))
                dm_embed.add_field(name="Причина", value=reason)
                dm_embed.add_field(name="Модератор", value=ctx.author.name)
                dm_embed.add_field(name="До", value=self.format_moscow_time(mute_until))
                dm_embed.set_footer(text="Время указано по МСК")
                await member.send(embed=dm_embed)
            except discord.Forbidden:
                pass
            except Exception as e:
                print(f"Ошибка отправки ЛС: {e}")

            # Отправляем лог
            try:
                log_channel = ctx.guild.get_channel(LOG_CHANNELS["MODERATION"])
                if log_channel:
                    log_embed = discord.Embed(
                        title="📝 ЛОГ: ВОЙС МУТ",
                        color=COLORS["MUTE"],
                        timestamp=moscow_time
                    )
                    log_embed.add_field(name="Пользователь", value=f"{member.mention} ({member.id})", inline=False)
                    log_embed.add_field(name="Модератор", value=f"{ctx.author.mention} ({ctx.author.id})", inline=False)
                    log_embed.add_field(name="Время", value=self.format_time(seconds), inline=True)
                    log_embed.add_field(name="Причина", value=reason, inline=True)
                    log_embed.add_field(name="До", value=self.format_moscow_time(mute_until), inline=True)
                    log_embed.add_field(name="ID наказания", value=f"#{punishment_id}", inline=True)
                    await log_channel.send(embed=log_embed)
            except Exception as e:
                print(f"Ошибка отправки лога: {e}")

        except discord.Forbidden:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="У бота нет прав для выдачи роли",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=False)
        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=False)
            traceback.print_exc()

    @commands.hybrid_command(name="unvmute", description="Размутить пользователя в голосовых каналах")
    async def unvmute(self, ctx, member: discord.Member, *, reason: str = "Не указана"):
        """Размутить пользователя в голосовых каналах"""
        # Проверка прав
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        # Проверка канала
        if not self.check_command_channel(ctx):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Эту команду можно использовать только в разрешенных каналах",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        try:
            # Получаем роль голосового мута
            voice_muted_role = ctx.guild.get_role(VOICE_MUTED_ROLE_ID)
            if not voice_muted_role:
                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description="Роль для голосового мута не найдена",
                    color=COLORS["ERROR"]
                )
                await ctx.send(embed=embed, ephemeral=False)
                return

            # Снимаем роль
            if voice_muted_role in member.roles:
                await member.remove_roles(voice_muted_role)

                # Деактивируем наказания в БД
                active_vmutes = self.db.get_active_punishments(member.id, "voice_mute")
                for vmute in active_vmutes:
                    self.db.deactivate_punishment(vmute['id'])

                moscow_time = self.get_moscow_time()

                # Создаем ембед
                embed = discord.Embed(
                    title="🔊 ВОЙС РАЗМУТ",
                    description=f"Пользователь {member.mention} был размучен в голосовых каналах",
                    color=COLORS["SUCCESS"],
                    timestamp=moscow_time
                )
                embed.add_field(name="👤 Пользователь",
                                value=f"{member.mention}\n`{member.name}#{member.discriminator}`",
                                inline=True)
                embed.add_field(name="🛡️ Модератор", value=ctx.author.mention, inline=True)
                embed.add_field(name="📝 Причина", value=reason, inline=False)
                embed.set_footer(text="МСК время")

                # Отправляем сообщение
                if ctx.interaction:
                    await ctx.interaction.response.send_message(embed=embed)
                else:
                    await ctx.send(embed=embed)

                # Уведомление пользователю в ЛС
                try:
                    dm_embed = discord.Embed(
                        title="🔊 ВАШ ВОЙС МУТ СНЯТ",
                        description=f"На сервере **{ctx.guild.name}** ваш голосовой мут был снят",
                        color=COLORS["SUCCESS"]
                    )
                    dm_embed.add_field(name="Причина", value=reason)
                    dm_embed.add_field(name="Модератор", value=ctx.author.name)
                    dm_embed.set_footer(text="Время указано по МСК")
                    await member.send(embed=dm_embed)
                except discord.Forbidden:
                    pass
                except Exception as e:
                    print(f"Ошибка отправки ЛС: {e}")

                # Отправляем лог
                try:
                    log_channel = ctx.guild.get_channel(LOG_CHANNELS["MODERATION"])
                    if log_channel:
                        log_embed = discord.Embed(
                            title="📝 ЛОГ: ВОЙС РАЗМУТ",
                            color=COLORS["SUCCESS"],
                            timestamp=moscow_time
                        )
                        log_embed.add_field(name="Пользователь", value=f"{member.mention} ({member.id})", inline=False)
                        log_embed.add_field(name="Модератор", value=f"{ctx.author.mention} ({ctx.author.id})",
                                            inline=False)
                        log_embed.add_field(name="Причина", value=reason, inline=True)
                        await log_channel.send(embed=log_embed)
                except Exception as e:
                    print(f"Ошибка отправки лога: {e}")

            else:
                embed = discord.Embed(
                    title="ℹ️ ИНФОРМАЦИЯ",
                    description="Пользователь не имеет роли голосового мута",
                    color=COLORS["INFO"]
                )
                if ctx.interaction:
                    await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
                else:
                    await ctx.send(embed=embed, ephemeral=True)

        except discord.Forbidden:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="У бота нет прав для снятия роли",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=False)
        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=False)
            traceback.print_exc()

    @commands.hybrid_command(name="vmuteinfo", description="Показать информацию о голосовых мутах пользователя")
    async def vmuteinfo(self, ctx, member: discord.Member = None):
        """Показать информацию о голосовых мутах пользователя"""
        if not member:
            member = ctx.author

        try:
            # Получаем активные голосовые муты
            voice_mutes = self.db.get_active_punishments(member.id, "voice_mute")

            moscow_time = self.get_moscow_time()

            embed = discord.Embed(
                title=f"📋 ИНФОРМАЦИЯ О ВОЙС МУТАХ",
                description=f"Пользователь: {member.mention}",
                color=COLORS["INFO"],
                timestamp=moscow_time
            )

            # Голосовые муты
            if voice_mutes:
                mute_info = []
                for vmute in voice_mutes:
                    if vmute['expires_at']:
                        expires_dt = datetime.strptime(vmute['expires_at'], '%Y-%m-%d %H:%M:%S')
                        expires = self.format_moscow_time(expires_dt)
                    else:
                        expires = "∞"
                    mute_info.append(f"**#{vmute['id']}** • {expires} • {vmute['reason']}")
                embed.add_field(name="🔇 Голосовые муты", value="\n".join(mute_info) or "Нет активных", inline=False)
            else:
                embed.add_field(name="🔇 Голосовые муты", value="Нет активных", inline=False)

            embed.set_thumbnail(url=member.display_avatar.url)
            embed.set_footer(text=f"ID: {member.id} • МСК время")

            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed)
            else:
                await ctx.send(embed=embed)

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Произошла ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await ctx.send(embed=embed, ephemeral=True)
            traceback.print_exc()


async def setup(bot):
    await bot.add_cog(VmuteCommands(bot))