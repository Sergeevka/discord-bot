import discord
from discord.ext import commands, tasks
from datetime import datetime, timedelta
from config import *
import traceback
import asyncio


class WarnCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.check_expired_warns.start()

    def cog_unload(self):
        """Остановка таска при выгрузке кога"""
        self.check_expired_warns.cancel()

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

    def check_command_channel(self, ctx):
        """Проверка что команда в правильном канале"""
        return ctx.channel.id in COMMAND_CHANNELS or ctx.channel.id == APPLICATION_CHANNEL

    @tasks.loop(minutes=1)
    async def check_expired_warns(self):
        """Проверка и снятие истекших варнов (10 дней)"""
        try:
            # Варны истекают через 10 дней
            expire_days = 10
            cutoff_time = (self.get_moscow_time() - timedelta(days=expire_days)).strftime('%Y-%m-%d %H:%M:%S')

            for guild in self.bot.guilds:
                guild_id = guild.id

                # Находим старые варны
                expired_warns = self.db.execute_query(
                    '''SELECT * FROM warns 
                       WHERE guild_id = ? 
                       AND is_active = 1 
                       AND created_at < ?''',
                    (guild_id, cutoff_time)
                )

                for warn in expired_warns:
                    try:
                        # Деактивируем варн с помощью правильного метода
                        # В зависимости от структуры вашей базы данных

                        # Вариант 1: Если есть метод update_warn
                        try:
                            self.db.execute_query(
                                '''UPDATE warns SET is_active = 0 
                                   WHERE id = ?''',
                                (warn['id'],)
                            )
                        # Вариант 2: Если используется другой метод
                        except:
                            # Удаляем варн из базы или помечаем как неактивный
                            self.db.execute_query(
                                '''UPDATE warns 
                                   SET is_active = 0, 
                                       expires_at = ? 
                                   WHERE id = ?''',
                                (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), warn['id'])
                            )

                        print(f"✅ Автоматически снят варн #{warn['id']} у пользователя {warn['username']}")

                    except Exception as e:
                        print(f"❌ Ошибка при снятии истекшего варна: {e}")
                        continue

        except Exception as e:
            print(f"❌ Ошибка в check_expired_warns: {e}")

    @check_expired_warns.before_loop
    async def before_check_expired_warns(self):
        """Ожидание готовности бота перед запуском таска"""
        await self.bot.wait_until_ready()

    async def check_warn_limit_and_punish(self, member, warn_count, reason, moderator, ctx):
        """Проверка лимита варнов и применение наказаний"""
        try:
            guild = ctx.guild
            moscow_time = self.get_moscow_time()

            if warn_count >= 3:
                # БАН НА 15 ДНЕЙ
                ban_duration = 15 * 24 * 3600  # 15 дней в секундах
                ban_until = datetime.utcnow() + timedelta(seconds=ban_duration)

                try:
                    await member.ban(
                        reason=f"3/3 варнов. Последний варн: {reason}",
                        delete_message_days=0
                    )

                    # Сохраняем бан в БД
                    try:
                        # Если есть метод add_punishment
                        punishment_id = self.db.add_punishment(
                            user_id=member.id,
                            username=f"{member.name}#{member.discriminator}",
                            moderator_id=moderator.id,
                            moderator_name=f"{moderator.name}#{moderator.discriminator}",
                            punishment_type="ban",
                            reason=f"Автобан за 3 варна. Последний: {reason}",
                            duration_seconds=ban_duration,
                            guild_id=guild.id
                        )
                    except:
                        # Альтернатива через execute_query
                        punishment_id = self.db.execute_query(
                            '''INSERT INTO punishments 
                               (user_id, username, moderator_id, moderator_name, 
                                punishment_type, reason, duration_seconds, guild_id)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                            (member.id, f"{member.name}#{member.discriminator}",
                             moderator.id, f"{moderator.name}#{moderator.discriminator}",
                             "ban", f"Автобан за 3 варна. Последний: {reason}",
                             ban_duration, guild.id)
                        )

                    # Сбрасываем все варны пользователя
                    active_warns = self.db.get_active_warns(member.id, guild.id)
                    for warn in active_warns:
                        # Помечаем варны как неактивные
                        self.db.execute_query(
                            '''UPDATE warns SET is_active = 0 
                               WHERE id = ?''',
                            (warn['id'],)
                        )

                    # Создаем ембед авто-бана
                    ban_embed = discord.Embed(
                        title="🔨 АВТОМАТИЧЕСКИЙ БАН",
                        description=f"Пользователь {member.mention} был забанен за 3 предупреждения",
                        color=COLORS["ERROR"],
                        timestamp=moscow_time
                    )
                    ban_embed.set_thumbnail(url=member.display_avatar.url)

                    ban_embed.add_field(name="👤 Пользователь",
                                        value=f"`{member.name}#{member.discriminator}`",
                                        inline=True)
                    ban_embed.add_field(name="📊 Варнов", value="3/3", inline=True)
                    ban_embed.add_field(name="⏱️ Срок", value="15 дней", inline=True)
                    ban_embed.add_field(name="📝 Причина",
                                        value=f"Достигнут лимит предупреждений\nПоследний варн: {reason}",
                                        inline=False)
                    ban_embed.add_field(name="🔓 Авторазбан",
                                        value=self.format_moscow_time(ban_until),
                                        inline=True)
                    ban_embed.set_footer(text=f"ID наказания: #{punishment_id} • МСК время")

                    # Отправляем в канал
                    await ctx.send(embed=ban_embed)

                    # Отправляем лог
                    try:
                        log_channel = guild.get_channel(LOG_CHANNELS["MODERATION"])
                        if log_channel:
                            log_embed = discord.Embed(
                                title="📝 ЛОГ: АВТОБАН ЗА 3 ВАРНА",
                                color=COLORS["ERROR"],
                                timestamp=moscow_time
                            )
                            log_embed.add_field(name="Пользователь", value=f"{member.mention} ({member.id})",
                                                inline=False)
                            log_embed.add_field(name="Модератор", value=f"{moderator.mention} ({moderator.id})",
                                                inline=False)
                            log_embed.add_field(name="Варны", value="3/3", inline=True)
                            log_embed.add_field(name="Срок", value="15 дней", inline=True)
                            log_embed.add_field(name="Причина", value=reason, inline=False)
                            log_embed.add_field(name="ID наказания", value=f"#{punishment_id}", inline=True)
                            await log_channel.send(embed=log_embed)
                    except Exception as e:
                        print(f"Ошибка отправки лога: {e}")

                    return True

                except discord.Forbidden:
                    error_embed = discord.Embed(
                        title="❌ ОШИБКА АВТО-БАНА",
                        description="У бота нет прав для бана пользователя",
                        color=COLORS["ERROR"]
                    )
                    await ctx.send(embed=error_embed)
                    return False

            elif warn_count == 2:
                # КИК ПРИ 2х ВАРНАХ
                try:
                    await member.kick(reason=f"2/3 варнов. Последний: {reason}")

                    # Создаем ембед кика
                    kick_embed = discord.Embed(
                        title="👢 АВТОМАТИЧЕСКИЙ КИК",
                        description=f"Пользователь {member.mention} был кикнут за 2 предупреждения",
                        color=COLORS["WARNING"],
                        timestamp=moscow_time
                    )
                    kick_embed.set_thumbnail(url=member.display_avatar.url)

                    kick_embed.add_field(name="👤 Пользователь",
                                         value=f"`{member.name}#{member.discriminator}`",
                                         inline=True)
                    kick_embed.add_field(name="📊 Варнов", value="2/3", inline=True)
                    kick_embed.add_field(name="📝 Причина",
                                         value=f"2 предупреждения из 3\nСледующий варн = бан на 15 дней",
                                         inline=False)
                    kick_embed.set_footer(text="МСК время")

                    await ctx.send(embed=kick_embed)

                    # Отправляем лог
                    try:
                        log_channel = guild.get_channel(LOG_CHANNELS["MODERATION"])
                        if log_channel:
                            log_embed = discord.Embed(
                                title="📝 ЛОГ: АВТОКИК ЗА 2 ВАРНА",
                                color=COLORS["WARNING"],
                                timestamp=moscow_time
                            )
                            log_embed.add_field(name="Пользователь", value=f"{member.mention} ({member.id})",
                                                inline=False)
                            log_embed.add_field(name="Модератор", value=f"{moderator.mention} ({moderator.id})",
                                                inline=False)
                            log_embed.add_field(name="Варны", value="2/3", inline=True)
                            log_embed.add_field(name="Причина", value=reason, inline=False)
                            await log_channel.send(embed=log_embed)
                    except Exception as e:
                        print(f"Ошибка отправки лога: {e}")

                    return True

                except discord.Forbidden:
                    # Если нет прав на кик, отправляем предупреждение
                    warning_embed = discord.Embed(
                        title="⚠️ ПРЕДУПРЕЖДЕНИЕ",
                        description=f"Пользователь {member.mention} имеет 2/3 варнов!",
                        color=COLORS["WARNING"]
                    )
                    warning_embed.add_field(name="Статус", value="Следующий варн = бан на 15 дней")
                    warning_embed.add_field(name="Ошибка", value="Нет прав для авто-кика")
                    await ctx.send(embed=warning_embed)
                    return False

        except Exception as e:
            print(f"❌ Ошибка в check_warn_limit_and_punish: {e}")
            traceback.print_exc()
            return False

    @commands.hybrid_command(name="warn", description="Выдать предупреждение пользователю")
    async def warn(self, ctx, member: discord.Member, *, reason: str = "Не указана"):
        """Выдать предупреждение пользователю"""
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
            # Добавляем варн в БД
            try:
                # Если есть метод add_warn
                warn_id = self.db.add_warn(
                    user_id=member.id,
                    username=f"{member.name}#{member.discriminator}",
                    moderator_id=ctx.author.id,
                    moderator_name=f"{ctx.author.name}#{ctx.author.discriminator}",
                    reason=reason,
                    guild_id=ctx.guild.id
                )
            except:
                # Альтернатива через execute_query
                warn_id = self.db.execute_query(
                    '''INSERT INTO warns 
                       (user_id, username, moderator_id, moderator_name, 
                        reason, guild_id, is_active, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, 1, ?)''',
                    (member.id, f"{member.name}#{member.discriminator}",
                     ctx.author.id, f"{ctx.author.name}#{ctx.author.discriminator}",
                     reason, ctx.guild.id,
                     datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
                )

            # Получаем количество активных варнов
            active_warns = self.db.get_active_warns(member.id, ctx.guild.id)
            warn_count = len(active_warns)

            moscow_time = self.get_moscow_time()

            # Создаем ембед
            embed = discord.Embed(
                title="⚠ ВЫДАНО ПРЕДУПРЕЖДЕНИЕ",
                description=f"Пользователь {member.mention} получил предупреждение",
                color=COLORS["WARNING"],
                timestamp=moscow_time
            )
            embed.set_thumbnail(url=member.display_avatar.url)

            embed.add_field(name="👤 Пользователь",
                            value=f"{member.mention}\n`{member.name}#{member.discriminator}`",
                            inline=True)
            embed.add_field(name="🛡️ Модератор", value=ctx.author.mention, inline=True)
            embed.add_field(name="📊 Всего варнов", value=f"`{warn_count}/3`", inline=True)
            embed.add_field(name="📝 Причина", value=reason, inline=False)
            embed.add_field(name="⏱️ Истекает", value="Через 10 дней", inline=True)
            embed.add_field(name="🆔 ID варна", value=f"`#{warn_id}`", inline=True)
            embed.set_footer(text="МСК время")

            # Отправляем сообщение
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed)
            else:
                await ctx.send(embed=embed)

            # Отправка в ЛС пользователю
            try:
                dm_embed = discord.Embed(
                    title="⚠ ВЫ ПОЛУЧИЛИ ПРЕДУПРЕЖДЕНИЕ",
                    description=f"На сервере **{ctx.guild.name}** вам выдали предупреждение",
                    color=COLORS["WARNING"]
                )
                dm_embed.add_field(name="Причина", value=reason)
                dm_embed.add_field(name="Модератор", value=ctx.author.name)
                dm_embed.add_field(name="Всего варнов", value=f"{warn_count}/3")
                dm_embed.add_field(name="Истекает", value="Через 10 дней")
                dm_embed.set_footer(text="2 варна = кик, 3 варна = бан на 15 дней • Время МСК")
                await member.send(embed=dm_embed)
            except discord.Forbidden:
                pass  # Не можем отправить ЛС
            except Exception as e:
                print(f"Ошибка отправки ЛС: {e}")

            # Отправляем лог
            try:
                log_channel = ctx.guild.get_channel(LOG_CHANNELS["MODERATION"])
                if log_channel:
                    log_embed = discord.Embed(
                        title="📝 ЛОГ: ВЫДАЧА ВАРНА",
                        color=COLORS["WARNING"],
                        timestamp=moscow_time
                    )
                    log_embed.add_field(name="Пользователь", value=f"{member.mention} ({member.id})", inline=False)
                    log_embed.add_field(name="Модератор", value=f"{ctx.author.mention} ({ctx.author.id})", inline=False)
                    log_embed.add_field(name="Варнов", value=f"{warn_count}/3", inline=True)
                    log_embed.add_field(name="Причина", value=reason, inline=True)
                    log_embed.add_field(name="ID варна", value=f"#{warn_id}", inline=True)
                    await log_channel.send(embed=log_embed)
            except Exception as e:
                print(f"Ошибка отправки лога: {e}")

            # Проверяем лимит варнов и применяем наказания
            await self.check_warn_limit_and_punish(member, warn_count, reason, ctx.author, ctx)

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

    @commands.hybrid_command(name="removewarn", description="Снять предупреждение")
    async def removewarn(self, ctx, warn_id: int, *, reason: str = "Не указана"):
        """Снять предупреждение по ID"""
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
            # Пытаемся снять варн с помощью правильного метода
            try:
                # Вариант 1: Если есть метод remove_warn
                success = self.db.remove_warn(warn_id)
            except:
                # Вариант 2: Обновляем статус варна
                result = self.db.execute_query(
                    '''UPDATE warns SET is_active = 0 
                       WHERE id = ? AND is_active = 1''',
                    (warn_id,)
                )
                success = result.rowcount > 0 if hasattr(result, 'rowcount') else True

            if success:
                moscow_time = self.get_moscow_time()

                embed = discord.Embed(
                    title="✅ ВАРН СНЯТ",
                    description=f"Предупреждение `#{warn_id}` было успешно снято",
                    color=COLORS["SUCCESS"],
                    timestamp=moscow_time
                )
                embed.add_field(name="🛡️ Модератор", value=ctx.author.mention, inline=True)
                embed.add_field(name="📝 Причина", value=reason, inline=False)
                embed.set_footer(text="МСК время")

                # Отправляем сообщение
                if ctx.interaction:
                    await ctx.interaction.response.send_message(embed=embed)
                else:
                    await ctx.send(embed=embed)

                # Отправляем лог
                try:
                    log_channel = ctx.guild.get_channel(LOG_CHANNELS["MODERATION"])
                    if log_channel:
                        log_embed = discord.Embed(
                            title="📝 ЛОГ: СНЯТИЕ ВАРНА",
                            color=COLORS["SUCCESS"],
                            timestamp=moscow_time
                        )
                        log_embed.add_field(name="Модератор", value=f"{ctx.author.mention} ({ctx.author.id})",
                                            inline=False)
                        log_embed.add_field(name="ID варна", value=f"#{warn_id}", inline=True)
                        log_embed.add_field(name="Причина", value=reason, inline=True)
                        await log_channel.send(embed=log_embed)
                except Exception as e:
                    print(f"Ошибка отправки лога: {e}")

            else:
                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description=f"Варн `#{warn_id}` не найден или уже снят",
                    color=COLORS["ERROR"]
                )
                if ctx.interaction:
                    await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
                else:
                    await ctx.send(embed=embed, ephemeral=True)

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

    @commands.hybrid_command(name="clearwarns", description="Очистить все предупреждения пользователя")
    async def clearwarns(self, ctx, member: discord.Member, *, reason: str = "Не указана"):
        """Очистить все предупреждения пользователя"""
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
            # Получаем активные варны пользователя
            active_warns = self.db.get_active_warns(member.id, ctx.guild.id)
            warn_count = len(active_warns)

            if warn_count == 0:
                embed = discord.Embed(
                    title="ℹ️ ИНФОРМАЦИЯ",
                    description=f"У {member.mention} нет активных предупреждений",
                    color=COLORS["INFO"]
                )
                if ctx.interaction:
                    await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
                else:
                    await ctx.send(embed=embed, ephemeral=True)
                return

            # Снимаем все варны
            removed_count = 0
            for warn in active_warns:
                # Используем правильный метод для удаления/деактивации
                try:
                    result = self.db.execute_query(
                        '''UPDATE warns SET is_active = 0 
                           WHERE id = ?''',
                        (warn['id'],)
                    )
                    removed_count += 1
                except Exception as e:
                    print(f"Ошибка при снятии варна {warn['id']}: {e}")

            moscow_time = self.get_moscow_time()

            embed = discord.Embed(
                title="✅ ВАРНЫ ОЧИЩЕНЫ",
                description=f"Все предупреждения пользователя {member.mention} были сняты",
                color=COLORS["SUCCESS"],
                timestamp=moscow_time
            )
            embed.add_field(name="👤 Пользователь",
                            value=f"{member.mention}\n`{member.name}#{member.discriminator}`",
                            inline=True)
            embed.add_field(name="🛡️ Модератор", value=ctx.author.mention, inline=True)
            embed.add_field(name="📊 Снято варнов", value=f"`{removed_count}`", inline=True)
            embed.add_field(name="📝 Причина", value=reason, inline=False)
            embed.set_footer(text="МСК время")

            # Отправляем сообщение
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed)
            else:
                await ctx.send(embed=embed)

            # Отправляем лог
            try:
                log_channel = ctx.guild.get_channel(LOG_CHANNELS["MODERATION"])
                if log_channel:
                    log_embed = discord.Embed(
                        title="📝 ЛОГ: ОЧИСТКА ВАРНОВ",
                        color=COLORS["SUCCESS"],
                        timestamp=moscow_time
                    )
                    log_embed.add_field(name="Пользователь", value=f"{member.mention} ({member.id})", inline=False)
                    log_embed.add_field(name="Модератор", value=f"{ctx.author.mention} ({ctx.author.id})", inline=False)
                    log_embed.add_field(name="Снято варнов", value=f"{removed_count}", inline=True)
                    log_embed.add_field(name="Причина", value=reason, inline=True)
                    await log_channel.send(embed=log_embed)
            except Exception as e:
                print(f"Ошибка отправки лога: {e}")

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

    @commands.hybrid_command(name="warns", description="Посмотреть предупреждения пользователя")
    async def warns(self, ctx, member: discord.Member = None):
        """Посмотреть предупреждения пользователя"""
        # Проверка прав
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        target = member or ctx.author
        active_warns = self.db.get_active_warns(target.id, ctx.guild.id)
        warn_count = len(active_warns)

        moscow_time = self.get_moscow_time()

        embed = discord.Embed(
            title=f"📊 ПРЕДУПРЕЖДЕНИЯ {target.name}",
            description=f"Предупреждения пользователя {target.mention}",
            color=COLORS["WARNING"],
            timestamp=moscow_time
        )
        embed.set_thumbnail(url=target.display_avatar.url)

        embed.add_field(name="👤 Пользователь",
                        value=f"{target.mention}\n`{target.name}#{target.discriminator}`",
                        inline=True)
        embed.add_field(name="📊 Активных варнов", value=f"`{warn_count}/3`", inline=True)

        if active_warns:
            for i, warn in enumerate(active_warns[:5], 1):
                created_at = datetime.strptime(warn['created_at'], '%Y-%m-%d %H:%M:%S')
                expires_at = created_at + timedelta(days=10)

                embed.add_field(
                    name=f"#{i} | ID: {warn['id']}",
                    value=f"**Причина:** {warn['reason']}\n"
                          f"**Модератор:** {warn['moderator_name']}\n"
                          f"**Выдано:** <t:{int(created_at.timestamp())}:R>\n"
                          f"**Истекает:** <t:{int(expires_at.timestamp())}:R>",
                    inline=False
                )

            if len(active_warns) > 5:
                embed.add_field(name="ℹ️",
                                value=f"Показано 5 из {len(active_warns)} активных варнов",
                                inline=False)
        else:
            embed.add_field(name="✅", value="Нет активных предупреждений", inline=False)

        # Информация о системе варнов
        info_text = (
            "**Система предупреждений:**\n"
            "• Варны истекают через **10 дней**\n"
            "• **2 варна** = автоматический кик\n"
            "• **3 варна** = бан на **15 дней**\n"
            "• Все времена указаны по **МСК**"
        )
        embed.add_field(name="📋 Информация", value=info_text, inline=False)

        embed.set_footer(text=f"ID: {target.id} • МСК время")

        if ctx.interaction:
            await ctx.interaction.response.send_message(embed=embed)
        else:
            await ctx.send(embed=embed)

    @commands.hybrid_command(name="warninfo", description="Подробная информация о варне")
    async def warninfo(self, ctx, warn_id: int):
        """Получить подробную информацию о варне"""
        # Проверка прав
        if not self.is_moderator(ctx.author):
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description="Нет прав для использования этой команды",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)
            return

        try:
            # Получаем информацию о варне
            warn_info = self.db.execute_query(
                "SELECT * FROM warns WHERE id = ?",
                (warn_id,)
            )

            if not warn_info:
                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description=f"Варн `#{warn_id}` не найден",
                    color=COLORS["ERROR"]
                )
                if ctx.interaction:
                    await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
                else:
                    await ctx.send(embed=embed, ephemeral=True)
                return

            warn = warn_info[0]
            moscow_time = self.get_moscow_time()

            # Получаем пользователя
            user_id = warn['user_id']
            member = ctx.guild.get_member(user_id)
            username = warn['username']

            created_at = datetime.strptime(warn['created_at'], '%Y-%m-%d %H:%M:%S')
            expires_at = created_at + timedelta(days=10)

            embed = discord.Embed(
                title=f"📋 ИНФОРМАЦИЯ О ВАРНЕ #{warn_id}",
                color=COLORS["INFO"],
                timestamp=moscow_time
            )

            embed.add_field(name="👤 Пользователь",
                            value=f"{member.mention if member else 'Не на сервере'}\n"
                                  f"Имя: {username}\n"
                                  f"ID: `{user_id}`",
                            inline=False)

            embed.add_field(name="🛡️ Модератор",
                            value=f"Имя: {warn['moderator_name']}\n"
                                  f"ID: `{warn['moderator_id']}`",
                            inline=True)

            embed.add_field(name="📝 Причина",
                            value=warn['reason'],
                            inline=True)

            embed.add_field(name="⏱️ Время выдачи",
                            value=f"<t:{int(created_at.timestamp())}:F>\n"
                                  f"(<t:{int(created_at.timestamp())}:R>)",
                            inline=True)

            embed.add_field(name="📅 Истекает",
                            value=f"<t:{int(expires_at.timestamp())}:F>\n"
                                  f"(<t:{int(expires_at.timestamp())}:R>)",
                            inline=True)

            status = "✅ Активен" if warn['is_active'] else "❌ Снят"
            embed.add_field(name="📊 Статус",
                            value=status,
                            inline=True)

            embed.set_footer(text="МСК время")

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
    await bot.add_cog(WarnCommands(bot))