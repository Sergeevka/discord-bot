import discord
from discord.ext import commands
from discord.ui import Button, View, Modal, TextInput, Select
from discord import TextStyle
from typing import Optional


class EmbedSystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.embed_builders = {}  # {user_id: embed_data}
        self.active_views = {}  # {user_id: EmbedCreateView}

    @commands.hybrid_command(
        name="embed",
        description="Создать embed сообщение с выбором канала и настройками"
    )
    @commands.has_permissions(administrator=True)
    async def embed_command(self, ctx):
        """Создание embed с выбором канала и упоминаний"""
        view = StartView(self)
        await ctx.send(
            "**Создание Embed сообщения**\n"
            "1. Нажмите кнопку 'Начать создание'\n"
            "2. Укажите канал и настройки упоминаний\n"
            "3. Заполните данные embed\n"
            "4. Отправьте в выбранный канал",
            view=view,
            ephemeral=True
        )


class StartView(View):
    def __init__(self, cog):
        super().__init__(timeout=300)
        self.cog = cog

    @discord.ui.button(label="🚀 Начать создание", style=discord.ButtonStyle.primary, emoji="🚀")
    async def start_creation(self, interaction: discord.Interaction, button: Button):
        modal = ChannelSelectModal(self.cog)
        await interaction.response.send_modal(modal)


class ChannelSelectModal(Modal, title="Шаг 1: Настройка отправки"):
    def __init__(self, cog):
        super().__init__()
        self.cog = cog

        self.channel_input = TextInput(
            label="Канал для отправки",
            placeholder="Введите ID канала или упоминание (#канал)",
            required=True,
            max_length=100
        )
        self.add_item(self.channel_input)

        self.mention_users = TextInput(
            label="Упоминать @everyone? (true/false)",
            placeholder="Введите true или false",
            required=True,
            default="false",
            max_length=5
        )
        self.add_item(self.mention_users)

    async def on_submit(self, interaction: discord.Interaction):
        mention_value = self.mention_users.value.strip().lower()
        if mention_value not in ["true", "false"]:
            await interaction.response.send_message(
                "❌ Неверное значение для упоминаний! Используйте **true** или **false**",
                ephemeral=True
            )
            return

        # Сохраняем данные
        self.cog.embed_builders[interaction.user.id] = {
            "channel": self.channel_input.value.strip(),
            "mention_users": mention_value == "true",
            "title": "",
            "description": "",
            "color": discord.Color.blue(),
            "image_url": "",
            "step": 1  # Указываем текущий шаг
        }

        # Создаем и отправляем View с кнопками
        view = EmbedCreateView(self.cog, interaction.user.id)
        self.cog.active_views[interaction.user.id] = view

        await interaction.response.send_message(
            "✅ **Шаг 1 завершен!**\n"
            "**Настройки сохранены:**\n"
            f"• Канал: {self.channel_input.value}\n"
            f"• Упоминания: {'Включены (@everyone)' if mention_value == 'true' else 'Выключены'}\n\n"
            "**Используйте кнопки ниже для продолжения:**\n"
            "• 📝 **Заполнить данные** - открыть форму для ввода текста и картинки\n"
            "• 👁️ **Предпросмотр** - посмотреть как будет выглядеть Embed\n"
            "• 📤 **Отправить** - отправить в указанный канал",
            view=view,
            ephemeral=True
        )


class EmbedCreateView(View):
    def __init__(self, cog, user_id):
        super().__init__(timeout=600)  # 10 минут
        self.cog = cog
        self.user_id = user_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "❌ Это меню создано для другого пользователя!",
                ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="📝 Заполнить данные", style=discord.ButtonStyle.primary, row=0, emoji="📝")
    async def fill_data_button(self, interaction: discord.Interaction, button: Button):
        """Кнопка для открытия формы заполнения данных"""
        embed_data = self.cog.embed_builders.get(self.user_id)
        if not embed_data:
            await interaction.response.send_message(
                "❌ Данные не найдены! Начните заново с /embed",
                ephemeral=True
            )
            return

        # Проверяем, заполнены ли канал и упоминания
        if "channel" not in embed_data or "mention_users" not in embed_data:
            await interaction.response.send_message(
                "❌ Сначала настройте канал и упоминания!",
                ephemeral=True
            )
            return

        modal = EmbedCreateModal(self.cog, self.user_id)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="👁️ Предпросмотр", style=discord.ButtonStyle.secondary, row=0, emoji="👁️")
    async def preview_button(self, interaction: discord.Interaction, button: Button):
        """Кнопка предпросмотра"""
        await self.update_preview(interaction)

    @discord.ui.button(label="📤 Отправить", style=discord.ButtonStyle.success, row=0, emoji="📤")
    async def send_button(self, interaction: discord.Interaction, button: Button):
        """Кнопка отправки"""
        await self.send_embed(interaction)

    async def update_preview(self, interaction: discord.Interaction):
        """Обновление предпросмотра"""
        embed_data = self.cog.embed_builders.get(self.user_id)
        if not embed_data:
            await interaction.response.send_message(
                "❌ Данные не найдены! Начните заново с /embed",
                ephemeral=True
            )
            return

        # Проверяем, заполнены ли обязательные поля
        if not embed_data.get("title") and not embed_data.get("description"):
            await interaction.response.send_message(
                "⚠️ **Внимание:** Embed пустой!\n"
                "Нажмите 'Заполнить данные' чтобы добавить заголовок или описание.",
                ephemeral=True
            )
            return

        # Создаем embed для предпросмотра
        embed = discord.Embed(
            title=embed_data.get("title") or "Без заголовка",
            description=embed_data.get("description") or "Без описания",
            color=embed_data.get("color", discord.Color.blue())
        )

        if embed_data.get("image_url"):
            embed.set_image(url=embed_data["image_url"])

        # Добавляем информацию о настройках
        embed.set_footer(
            text=f"Упоминания: {'ВКЛ' if embed_data.get('mention_users') else 'ВЫКЛ'} | Канал: {embed_data.get('channel', 'Не указан')}")

        mention_text = "@everyone" if embed_data.get("mention_users") else "Упоминания выключены"

        await interaction.response.send_message(
            f"**🔍 Предпросмотр Embed:**\n"
            f"• **Упоминания:** {mention_text}\n"
            f"• **Канал:** {embed_data.get('channel', 'Не указан')}\n"
            f"• **Цвет:** `{str(embed.color)}`",
            embed=embed,
            ephemeral=True
        )

    async def send_embed(self, interaction: discord.Interaction):
        """Отправка embed в указанный канал"""
        embed_data = self.cog.embed_builders.get(self.user_id)
        if not embed_data:
            await interaction.response.send_message(
                "❌ Данные не найдены! Начните заново с /embed",
                ephemeral=True
            )
            return

        # Проверяем, заполнены ли данные
        if not embed_data.get("title") and not embed_data.get("description"):
            await interaction.response.send_message(
                "❌ Embed пустой! Заполните хотя бы заголовок или описание.",
                ephemeral=True
            )
            return

        # Получаем канал
        channel_input = embed_data["channel"]
        guild = interaction.guild

        try:
            channel = None

            # Парсим ID канала из разных форматов
            if channel_input.isdigit():
                channel = guild.get_channel(int(channel_input))
            elif channel_input.startswith('<#') and channel_input.endswith('>'):
                channel_id = channel_input[2:-1]
                if channel_id.isdigit():
                    channel = guild.get_channel(int(channel_id))
            else:
                # Попробуем найти по имени
                for ch in guild.text_channels:
                    if channel_input.lower() in ch.name.lower():
                        channel = ch
                        break

            if not channel:
                await interaction.response.send_message(
                    "❌ Канал не найден! Проверьте правильность ввода.",
                    ephemeral=True
                )
                return

            if not isinstance(channel, discord.TextChannel):
                await interaction.response.send_message(
                    "❌ Указанный канал не является текстовым!",
                    ephemeral=True
                )
                return

            # Проверяем права бота
            bot_member = guild.get_member(self.cog.bot.user.id)
            if not channel.permissions_for(bot_member).send_messages:
                await interaction.response.send_message(
                    "❌ У бота нет прав отправлять сообщения в этот канал!",
                    ephemeral=True
                )
                return

            # Создаем финальный embed
            final_embed = discord.Embed(
                title=embed_data.get("title") or None,
                description=embed_data.get("description") or None,
                color=embed_data.get("color", discord.Color.blue())
            )

            if embed_data.get("image_url"):
                final_embed.set_image(url=embed_data["image_url"])

            # Подготавливаем контент
            content = "@everyone" if embed_data.get("mention_users") else None

            # Отправляем сообщение
            await channel.send(content=content, embed=final_embed)

            # Очищаем данные
            if self.user_id in self.cog.embed_builders:
                del self.cog.embed_builders[self.user_id]
            if self.user_id in self.cog.active_views:
                del self.cog.active_views[self.user_id]

            # Отключаем все кнопки
            for child in self.children:
                child.disabled = True

            await interaction.response.edit_message(
                content=f"✅ **Embed успешно отправлен в {channel.mention}!**\n"
                        f"• Заголовок: {embed_data.get('title', 'Не указан')}\n"
                        f"• Упоминания: {'Включены' if embed_data.get('mention_users') else 'Выключены'}\n"
                        f"• Картинка: {'Добавлена' if embed_data.get('image_url') else 'Нет'}",
                view=self
            )

        except Exception as e:
            await interaction.response.send_message(
                f"❌ Ошибка при отправке: {str(e)[:100]}",
                ephemeral=True
            )


class EmbedCreateModal(Modal, title="Шаг 2: Заполнение данных Embed"):
    def __init__(self, cog, user_id):
        super().__init__()
        self.cog = cog
        self.user_id = user_id

        self.title_input = TextInput(
            label="Заголовок (необязательно)",
            placeholder="Введите заголовок для embed...",
            required=False,
            max_length=256
        )
        self.add_item(self.title_input)

        self.description_input = TextInput(
            label="Основной текст (необязательно)",
            placeholder="Введите основной текст embed...",
            style=TextStyle.paragraph,
            required=False,
            max_length=4000
        )
        self.add_item(self.description_input)

        self.image_input = TextInput(
            label="URL картинки (необязательно)",
            placeholder="Введите прямой URL адрес картинки...",
            required=False
        )
        self.add_item(self.image_input)

        self.color_input = TextInput(
            label="Цвет в HEX (например: #FF0000)",
            placeholder="Оставьте пустым для синего цвета...",
            required=False,
            max_length=7
        )
        self.add_item(self.color_input)

    async def on_submit(self, interaction: discord.Interaction):
        embed_data = self.cog.embed_builders.get(self.user_id)
        if not embed_data:
            await interaction.response.send_message(
                "❌ Данные не найдены! Начните заново с /embed",
                ephemeral=True
            )
            return

        # Обновляем данные
        embed_data["title"] = self.title_input.value if self.title_input.value else ""
        embed_data["description"] = self.description_input.value if self.description_input.value else ""

        # Обрабатываем URL картинки
        image_url = self.image_input.value.strip()
        if image_url and (image_url.startswith('http://') or image_url.startswith('https://')):
            embed_data["image_url"] = image_url
        else:
            embed_data["image_url"] = ""

        # Обрабатываем цвет
        color_input = self.color_input.value.strip()
        if color_input:
            if color_input.startswith('#') and len(color_input) == 7:
                try:
                    embed_data["color"] = discord.Color(int(color_input[1:], 16))
                except:
                    embed_data["color"] = discord.Color.blue()
            else:
                try:
                    # Пробуем как десятичное число
                    embed_data["color"] = discord.Color(int(color_input))
                except:
                    embed_data["color"] = discord.Color.blue()
        else:
            embed_data["color"] = discord.Color.blue()

        await interaction.response.send_message(
            "✅ **Данные сохранены!**\n"
            f"• Заголовок: {'Добавлен' if embed_data['title'] else 'Нет'}\n"
            f"• Описание: {'Добавлено' if embed_data['description'] else 'Нет'}\n"
            f"• Картинка: {'Добавлена' if embed_data['image_url'] else 'Нет'}\n"
            f"• Цвет: `{str(embed_data['color'])}`\n\n"
            "Теперь вы можете:\n"
            "• 👁️ **Предпросмотр** - посмотреть результат\n"
            "• 📤 **Отправить** - отправить в канал",
            ephemeral=True
        )


async def setup(bot):
    await bot.add_cog(EmbedSystem(bot))