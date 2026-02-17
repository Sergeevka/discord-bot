import discord
from discord.ext import commands
from datetime import datetime
import asyncio
import traceback
from config import *


class PrivateVoice(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.db = bot.db
        self.active_channels = {}  # {channel_id: owner_id}
        self.user_channels = {}  # {user_id: channel_id}
        self.pending_invites = {}  # {user_id: channel_id}

    @commands.hybrid_command(
        name="создать-приватку",
        description="Создать приватный голосовой канал"
    )
    @discord.app_commands.describe(
        название="Название канала",
        лимит="Лимит участников (0 = без лимита)"
    )
    async def create_private(self, ctx, название: str = "Приватный канал", лимит: int = 0):
        """Создание приватного голосового канала"""
        try:
            # Проверяем, есть ли у пользователя уже канал
            if ctx.author.id in self.user_channels:
                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description="У вас уже есть активный приватный канал!",
                    color=COLORS["ERROR"]
                )
                await ctx.send(embed=embed, ephemeral=True)
                return

            # Получаем категорию из конфига
            category = ctx.guild.get_channel(VOICE_CATEGORY_ID)
            if not category:
                # Если категории нет, создаем в общих каналах
                category = None

            # Создаем канал
            overwrites = {
                ctx.guild.default_role: discord.PermissionOverwrite(
                    connect=False,
                    view_channel=True
                ),
                ctx.author: discord.PermissionOverwrite(
                    connect=True,
                    speak=True,
                    stream=True,
                    use_voice_activation=True,
                    mute_members=True,
                    deafen_members=True,
                    move_members=True,
                    manage_channels=True
                )
            }

            # Даем права модераторам
            for role_id in MODERATOR_ROLES + ADMIN_ROLES:
                role = ctx.guild.get_role(role_id)
                if role:
                    overwrites[role] = discord.PermissionOverwrite(
                        connect=True,
                        speak=True,
                        view_channel=True,
                        mute_members=True,
                        deafen_members=True,
                        move_members=True
                    )

            # Создаем канал
            voice_channel = await ctx.guild.create_voice_channel(
                name=название,
                category=category,
                user_limit=лимит if 0 <= лимит <= 99 else 0,
                overwrites=overwrites,
                reason=f"Приватный канал для {ctx.author.name}"
            )

            # Сохраняем в памяти
            self.active_channels[voice_channel.id] = ctx.author.id
            self.user_channels[ctx.author.id] = voice_channel.id

            # Сохраняем в базу
            self.db.add_private_channel(
                guild_id=ctx.guild.id,
                channel_id=voice_channel.id,
                owner_id=ctx.author.id,
                channel_name=название
            )

            # Отправляем сообщение с управлением
            embed = discord.Embed(
                title="🎤 ПРИВАТНЫЙ КАНАЛ СОЗДАН",
                description=f"Канал **{voice_channel.name}** успешно создан!\n\n"
                            f"**Доступные функции:**",
                color=COLORS["SUCCESS"]
            )

            embed.add_field(
                name="👥 Управление участниками",
                value="• Пригласить пользователя\n• Выгнать пользователя\n• Закрыть/открыть канал",
                inline=False
            )

            embed.add_field(
                name="⚙️ Настройки канала",
                value="• Изменить название\n• Изменить лимит\n• Передать владение\n• Удалить канал",
                inline=False
            )

            embed.set_footer(text="Используйте кнопки ниже для управления")

            # Создаем view с кнопками
            view = ChannelControlView(voice_channel, ctx.author, self)

            # Отправляем сообщение
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed, view=view, ephemeral=True)
            else:
                await ctx.send(embed=embed, view=view, delete_after=300)

            # Перемещаем пользователя в канал, если он в войсе
            if ctx.author.voice and ctx.author.voice.channel:
                try:
                    await ctx.author.move_to(voice_channel)
                except:
                    pass
            else:
                # Если пользователь не в войсе, отправляем инструкцию
                embed_info = discord.Embed(
                    title="🎧 ПРИСОЕДИНИТЕСЬ",
                    description=f"Присоединитесь к вашему каналу: {voice_channel.mention}",
                    color=COLORS["INFO"]
                )
                await ctx.author.send(embed=embed_info)

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Не удалось создать канал: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await ctx.send(embed=embed, ephemeral=True)
            traceback.print_exc()

    @commands.hybrid_command(
        name="удалить-приватку",
        description="Удалить ваш приватный канал"
    )
    async def delete_private(self, ctx):
        """Удаление приватного канала"""
        try:
            if ctx.author.id not in self.user_channels:
                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description="У вас нет активного приватного канала!",
                    color=COLORS["ERROR"]
                )
                await ctx.send(embed=embed, ephemeral=True)
                return

            channel_id = self.user_channels[ctx.author.id]
            channel = ctx.guild.get_channel(channel_id)

            if not channel:
                # Канал уже удален, очищаем данные
                self.user_channels.pop(ctx.author.id, None)
                self.active_channels.pop(channel_id, None)

                embed = discord.Embed(
                    title="❌ ОШИБКА",
                    description="Ваш канал уже был удален!",
                    color=COLORS["ERROR"]
                )
                await ctx.send(embed=embed, ephemeral=True)
                return

            # Подтверждение удаления
            embed = discord.Embed(
                title="⚠️ ПОДТВЕРЖДЕНИЕ УДАЛЕНИЯ",
                description=f"Вы уверены, что хотите удалить канал **{channel.name}**?\n"
                            "Это действие нельзя отменить!",
                color=COLORS["WARNING"]
            )

            view = ConfirmDeleteView(channel, ctx.author, self)

            if ctx.interaction:
                await ctx.interaction.response.send_message(embed=embed, view=view, ephemeral=True)
            else:
                await ctx.send(embed=embed, view=view, ephemeral=True)

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed, ephemeral=True)

    @commands.hybrid_command(
        name="приватки",
        description="Список активных приватных каналов"
    )
    @commands.has_any_role(*MODERATOR_ROLES, *ADMIN_ROLES)
    async def list_privates(self, ctx):
        """Список активных приватных каналов"""
        try:
            # Получаем активные каналы из базы
            channels = self.db.get_active_private_channels(ctx.guild.id)

            if not channels:
                embed = discord.Embed(
                    title="📊 АКТИВНЫЕ ПРИВАТНЫЕ КАНАЛЫ",
                    description="На сервере нет активных приватных каналов.",
                    color=COLORS["INFO"]
                )
                await ctx.send(embed=embed)
                return

            embed = discord.Embed(
                title="📊 АКТИВНЫЕ ПРИВАТНЫЕ КАНАЛЫ",
                description=f"Всего каналов: {len(channels)}",
                color=COLORS["INFO"]
            )

            for i, channel_data in enumerate(channels[:10], 1):
                channel = ctx.guild.get_channel(channel_data['channel_id'])
                owner = ctx.guild.get_member(channel_data['owner_id'])

                if channel and owner:
                    members = len(channel.members) if channel.members else 0
                    limit = f"/{channel.user_limit}" if channel.user_limit > 0 else ""

                    embed.add_field(
                        name=f"#{i} {channel.name}",
                        value=f"👑 Владелец: {owner.mention}\n"
                              f"👥 Участники: {members}{limit}\n"
                              f"🆔 ID: {channel.id}",
                        inline=False
                    )

            if len(channels) > 10:
                embed.set_footer(text=f"Показано 10 из {len(channels)} каналов")

            await ctx.send(embed=embed)

        except Exception as e:
            embed = discord.Embed(
                title="❌ ОШИБКА",
                description=f"Ошибка: {str(e)[:100]}",
                color=COLORS["ERROR"]
            )
            await ctx.send(embed=embed)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        """Обработка событий голосовых каналов"""
        try:
            # Если пользователь покинул канал
            if before.channel and before.channel.id in self.active_channels:
                # Проверяем, владелец ли это
                owner_id = self.active_channels.get(before.channel.id)

                if owner_id == member.id:
                    # Владелец покинул канал
                    if len(before.channel.members) == 0:
                        # Канал пуст - удаляем через 2 минуты
                        await self.schedule_channel_deletion(before.channel)

                elif member.id in self.pending_invites:
                    # Участник покинул приглашенный канал
                    channel_id = self.pending_invites.pop(member.id, None)
                    if channel_id == before.channel.id:
                        # Забираем права
                        overwrites = before.channel.overwrites
                        overwrites[member] = discord.PermissionOverwrite(connect=False)
                        await before.channel.edit(overwrites=overwrites)

            # Если пользователь зашел в чужой приватный канал без прав
            if after.channel and after.channel.id in self.active_channels:
                owner_id = self.active_channels.get(after.channel.id)

                if owner_id != member.id:
                    # Проверяем есть ли у него права
                    overwrites = after.channel.overwrites_for(member)
                    if not overwrites.connect:
                        # Если нет прав - кикаем
                        try:
                            await member.move_to(None)
                            await member.send(f"❌ У вас нет доступа к каналу {after.channel.name}")
                        except:
                            pass

        except Exception as e:
            print(f"Ошибка в on_voice_state_update: {e}")

    async def schedule_channel_deletion(self, channel):
        """Планирование удаления пустого канала"""
        await asyncio.sleep(120)  # Ждем 2 минуты

        if len(channel.members) == 0:
            try:
                # Находим владельца
                owner_id = self.active_channels.get(channel.id)

                if owner_id:
                    # Очищаем данные
                    self.user_channels.pop(owner_id, None)
                    self.active_channels.pop(channel.id, None)

                    # Обновляем базу
                    self.db.delete_private_channel(channel.id)

                    # Удаляем канал
                    await channel.delete(reason="Канал пуст")

                    # Уведомляем владельца
                    owner = channel.guild.get_member(owner_id)
                    if owner:
                        try:
                            embed = discord.Embed(
                                title="🗑️ КАНАЛ УДАЛЕН",
                                description=f"Ваш канал **{channel.name}** был удален, так как был пуст более 2 минут.",
                                color=COLORS["INFO"]
                            )
                            await owner.send(embed=embed)
                        except:
                            pass

            except Exception as e:
                print(f"Ошибка при удалении канала: {e}")


class ChannelControlView(discord.ui.View):
    """View для управления приватным каналом"""

    def __init__(self, channel, owner, cog):
        super().__init__(timeout=None)
        self.channel = channel
        self.owner = owner
        self.cog = cog

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        """Проверка, что взаимодействует владелец канала"""
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message(
                "❌ Только владелец канала может использовать эту панель!",
                ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="🔒 Закрыть", style=discord.ButtonStyle.danger, row=0)
    async def lock_channel(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Закрыть канал для всех"""
        await interaction.response.defer(ephemeral=True)

        overwrites = self.channel.overwrites
        overwrites[self.channel.guild.default_role] = discord.PermissionOverwrite(connect=False)

        await self.channel.edit(overwrites=overwrites)

        embed = discord.Embed(
            title="✅ КАНАЛ ЗАКРЫТ",
            description=f"Канал **{self.channel.name}** теперь закрыт для новых участников.",
            color=COLORS["SUCCESS"]
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @discord.ui.button(label="🔓 Открыть", style=discord.ButtonStyle.success, row=0)
    async def unlock_channel(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Открыть канал для всех"""
        await interaction.response.defer(ephemeral=True)

        overwrites = self.channel.overwrites
        overwrites[self.channel.guild.default_role] = discord.PermissionOverwrite(connect=True)

        await self.channel.edit(overwrites=overwrites)

        embed = discord.Embed(
            title="✅ КАНАЛ ОТКРЫТ",
            description=f"Канал **{self.channel.name}** теперь открыт для всех.",
            color=COLORS["SUCCESS"]
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @discord.ui.button(label="👥 Пригласить", style=discord.ButtonStyle.primary, row=1)
    async def invite_member(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Пригласить участника в канал"""
        await interaction.response.send_modal(InviteModal(self.channel, self.cog))

    @discord.ui.button(label="🚫 Выгнать", style=discord.ButtonStyle.danger, row=1)
    async def kick_member(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Выгнать участника из канала"""
        await interaction.response.send_modal(KickModal(self.channel))

    @discord.ui.button(label="✏️ Переименовать", style=discord.ButtonStyle.secondary, row=2)
    async def rename_channel(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Переименовать канал"""
        await interaction.response.send_modal(RenameModal(self.channel))

    @discord.ui.button(label="👑 Передать", style=discord.ButtonStyle.primary, row=2)
    async def transfer_ownership(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Передать владение каналом"""
        await interaction.response.send_modal(TransferModal(self.channel, self.owner, self.cog))

    @discord.ui.button(label="📊 Лимит", style=discord.ButtonStyle.secondary, row=3)
    async def set_limit(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Установить лимит участников"""
        await interaction.response.send_modal(LimitModal(self.channel))

    @discord.ui.button(label="🗑️ Удалить", style=discord.ButtonStyle.danger, row=3)
    async def delete_channel(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Удалить канал"""
        confirm_view = ConfirmDeleteView(self.channel, self.owner, self.cog)

        embed = discord.Embed(
            title="⚠️ ПОДТВЕРЖДЕНИЕ УДАЛЕНИЯ",
            description=f"Вы уверены, что хотите удалить канал **{self.channel.name}**?\n"
                        "Это действие нельзя отменить!",
            color=COLORS["WARNING"]
        )

        await interaction.response.send_message(embed=embed, view=confirm_view, ephemeral=True)


class InviteModal(discord.ui.Modal, title="Пригласить участника"):
    def __init__(self, channel, cog):
        super().__init__()
        self.channel = channel
        self.cog = cog

    user_id = discord.ui.TextInput(
        label="ID пользователя",
        placeholder="Введите ID пользователя",
        required=True
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        try:
            user_id = int(self.user_id.value)
            member = interaction.guild.get_member(user_id)

            if not member:
                await interaction.followup.send(
                    f"❌ Пользователь с ID `{user_id}` не найден на сервере!",
                    ephemeral=True
                )
                return

            # Даем права на подключение
            overwrites = self.channel.overwrites
            overwrites[member] = discord.PermissionOverwrite(connect=True)

            await self.channel.edit(overwrites=overwrites)

            # Сохраняем в pending invites
            self.cog.pending_invites[member.id] = self.channel.id

            # Отправляем приглашение
            try:
                embed = discord.Embed(
                    title="🎤 ПРИГЛАШЕНИЕ В КАНАЛ",
                    description=f"Вы были приглашены в приватный голосовой канал!\n\n"
                                f"**Канал:** {self.channel.name}\n"
                                f"**Пригласил:** {interaction.user.mention}\n\n"
                                f"Присоединяйтесь: {self.channel.mention}",
                    color=COLORS["SUCCESS"]
                )
                await member.send(embed=embed)
            except:
                pass  # Если ЛС закрыты

            embed = discord.Embed(
                title="✅ ПРИГЛАШЕНИЕ ОТПРАВЛЕНО",
                description=f"Пользователь {member.mention} приглашен в канал!",
                color=COLORS["SUCCESS"]
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

        except ValueError:
            await interaction.followup.send(
                "❌ Неверный формат ID пользователя!",
                ephemeral=True
            )
        except Exception as e:
            await interaction.followup.send(
                f"❌ Ошибка: {str(e)[:100]}",
                ephemeral=True
            )


class KickModal(discord.ui.Modal, title="Выгнать участника"):
    def __init__(self, channel):
        super().__init__()
        self.channel = channel

    user_id = discord.ui.TextInput(
        label="ID пользователя",
        placeholder="Введите ID пользователя для выгона",
        required=True
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        try:
            user_id = int(self.user_id.value)
            member = interaction.guild.get_member(user_id)

            if not member:
                await interaction.followup.send(
                    f"❌ Пользователь с ID `{user_id}` не найден на сервере!",
                    ephemeral=True
                )
                return

            # Если пользователь в канале - отключаем
            if member.voice and member.voice.channel == self.channel:
                await member.move_to(None)

            # Забираем права на подключение
            overwrites = self.channel.overwrites
            overwrites[member] = discord.PermissionOverwrite(connect=False)

            await self.channel.edit(overwrites=overwrites)

            embed = discord.Embed(
                title="✅ ПОЛЬЗОВАТЕЛЬ ВЫГНАН",
                description=f"Пользователь {member.mention} выгнан из канала!",
                color=COLORS["SUCCESS"]
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

        except ValueError:
            await interaction.followup.send(
                "❌ Неверный формат ID пользователя!",
                ephemeral=True
            )
        except Exception as e:
            await interaction.followup.send(
                f"❌ Ошибка: {str(e)[:100]}",
                ephemeral=True
            )


class RenameModal(discord.ui.Modal, title="Переименовать канал"):
    def __init__(self, channel):
        super().__init__()
        self.channel = channel

    new_name = discord.ui.TextInput(
        label="Новое название",
        placeholder="Введите новое название для канала",
        required=True,
        max_length=32
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        try:
            old_name = self.channel.name
            await self.channel.edit(name=self.new_name.value)

            # Обновляем в базе
            cog = interaction.client.get_cog('PrivateVoice')
            if cog:
                cog.db.update_private_channel(
                    channel_id=self.channel.id,
                    channel_name=self.new_name.value
                )

            embed = discord.Embed(
                title="✅ КАНАЛ ПЕРЕИМЕНОВАН",
                description=f"Канал переименован:\n**{old_name}** → **{self.new_name.value}**",
                color=COLORS["SUCCESS"]
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

        except Exception as e:
            await interaction.followup.send(
                f"❌ Ошибка: {str(e)[:100]}",
                ephemeral=True
            )


class TransferModal(discord.ui.Modal, title="Передать владение каналом"):
    def __init__(self, channel, current_owner, cog):
        super().__init__()
        self.channel = channel
        self.current_owner = current_owner
        self.cog = cog

    new_owner_id = discord.ui.TextInput(
        label="ID нового владельца",
        placeholder="Введите ID нового владельца канала",
        required=True
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        try:
            new_owner_id = int(self.new_owner_id.value)
            new_owner = interaction.guild.get_member(new_owner_id)

            if not new_owner:
                await interaction.followup.send(
                    f"❌ Пользователь с ID `{new_owner_id}` не найден на сервере!",
                    ephemeral=True
                )
                return

            # Обновляем права
            overwrites = self.channel.overwrites

            # Старому владельцу оставляем только connect
            overwrites[self.current_owner] = discord.PermissionOverwrite(connect=True)

            # Новому владельцу даем полные права
            overwrites[new_owner] = discord.PermissionOverwrite(
                connect=True,
                speak=True,
                mute_members=True,
                deafen_members=True,
                move_members=True,
                manage_channels=True
            )

            await self.channel.edit(overwrites=overwrites)

            # Обновляем в памяти
            self.cog.active_channels[self.channel.id] = new_owner.id
            self.cog.user_channels.pop(self.current_owner.id, None)
            self.cog.user_channels[new_owner.id] = self.channel.id

            # Обновляем в базе
            self.cog.db.update_private_channel(
                channel_id=self.channel.id,
                new_owner_id=new_owner.id
            )

            # Отправляем уведомление новому владельцу
            try:
                embed = discord.Embed(
                    title="👑 ВЫ СТАЛИ ВЛАДЕЛЬЦЕМ КАНАЛА",
                    description=f"Вам передан канал **{self.channel.name}**\n\n"
                                f"Передал: {self.current_owner.mention}",
                    color=COLORS["SUCCESS"]
                )
                await new_owner.send(embed=embed)
            except:
                pass

            embed = discord.Embed(
                title="✅ ВЛАДЕНИЕ ПЕРЕДАНО",
                description=f"Владение каналом передано {new_owner.mention}!",
                color=COLORS["SUCCESS"]
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

        except ValueError:
            await interaction.followup.send(
                "❌ Неверный формат ID пользователя!",
                ephemeral=True
            )
        except Exception as e:
            await interaction.followup.send(
                f"❌ Ошибка: {str(e)[:100]}",
                ephemeral=True
            )


class LimitModal(discord.ui.Modal, title="Установить лимит участников"):
    def __init__(self, channel):
        super().__init__()
        self.channel = channel

    limit = discord.ui.TextInput(
        label="Лимит участников (0-99)",
        placeholder="Введите лимит (0 = без лимита)",
        required=True,
        max_length=2
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        try:
            limit = int(self.limit.value)
            if limit < 0 or limit > 99:
                await interaction.followup.send(
                    "❌ Лимит должен быть от 0 до 99!",
                    ephemeral=True
                )
                return

            await self.channel.edit(user_limit=limit)

            if limit == 0:
                limit_text = "без лимита"
            else:
                limit_text = f"до {limit} участников"

            embed = discord.Embed(
                title="✅ ЛИМИТ УСТАНОВЛЕН",
                description=f"Лимит канала установлен: **{limit_text}**",
                color=COLORS["SUCCESS"]
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

        except ValueError:
            await interaction.followup.send(
                "❌ Введите число от 0 до 99!",
                ephemeral=True
            )
        except Exception as e:
            await interaction.followup.send(
                f"❌ Ошибка: {str(e)[:100]}",
                ephemeral=True
            )


class ConfirmDeleteView(discord.ui.View):
    """View для подтверждения удаления"""

    def __init__(self, channel, owner, cog):
        super().__init__(timeout=60)
        self.channel = channel
        self.owner = owner
        self.cog = cog

    @discord.ui.button(label="✅ Да, удалить", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)

        try:
            # Удаляем из памяти
            self.cog.user_channels.pop(self.owner.id, None)
            self.cog.active_channels.pop(self.channel.id, None)

            # Удаляем из базы
            self.cog.db.delete_private_channel(self.channel.id)

            # Удаляем канал
            await self.channel.delete()

            embed = discord.Embed(
                title="✅ КАНАЛ УДАЛЕН",
                description="Канал успешно удален!",
                color=COLORS["SUCCESS"]
            )
            await interaction.followup.send(embed=embed, ephemeral=True)

        except Exception as e:
            await interaction.followup.send(
                f"❌ Ошибка при удалении: {str(e)[:100]}",
                ephemeral=True
            )

    @discord.ui.button(label="❌ Отмена", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        await interaction.delete_original_response()


async def setup(bot):
    await bot.add_cog(PrivateVoice(bot))