import discord
from discord.ext import commands
import asyncio


class ThreadCreator(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="veh",
        description="Создать несколько веток в указанном канале с приветственным сообщением"
    )
    @commands.has_permissions(manage_threads=True, manage_messages=True)
    @discord.app_commands.describe(
        channel="Канал для создания веток",
        amount="Количество веток для создания (1-50)",
        prefix="Префикс для названий веток"
    )
    async def veh_command(self, ctx, channel: discord.TextChannel, amount: int = 1, prefix: str = "Сервер"):
        """Создает указанное количество веток в канале с приветственным сообщением"""

        # Проверка прав бота
        bot_member = channel.guild.get_member(self.bot.user.id)
        if not channel.permissions_for(bot_member).create_public_threads:
            await ctx.send(f"❌ У бота нет прав создавать ветки в канале {channel.mention}!", ephemeral=True)
            return

        if not channel.permissions_for(bot_member).send_messages_in_threads:
            await ctx.send(f"❌ У бота нет прав отправлять сообщения в ветках!", ephemeral=True)
            return

        # Ограничение количества
        if amount < 1:
            await ctx.send("❌ Количество веток должно быть больше 0!", ephemeral=True)
            return
        if amount > 50:
            await ctx.send("⚠️ Слишком много веток! Установлено ограничение в 50.", ephemeral=True)
            amount = 50

        # Отправляем начальное сообщение
        initial_embed = discord.Embed(
            title="🔄 Создание веток",
            description=f"Начинаю создание **{amount}** веток в {channel.mention}...",
            color=discord.Color.orange()
        )
        initial_embed.add_field(name="Формат названий", value=f"`{prefix} #1`, `{prefix} #2`, ...")
        initial_embed.set_footer(text="Это может занять некоторое время...")

        await ctx.send(embed=initial_embed, ephemeral=True)

        # Создаем ветки
        created_threads = []
        failed_threads = []

        for i in range(1, amount + 1):
            try:
                thread_name = f"{prefix} #{i}"

                # Создаем сообщение-основание для ветки
                temp_message = await channel.send(f"**Создание ветки:** `{thread_name}`")

                # Создаем ветку из сообщения
                thread = await temp_message.create_thread(
                    name=thread_name,
                    auto_archive_duration=1440,  # 24 часа
                    reason=f"Создано через команду {ctx.author}"
                )

                # Отправляем Embed сообщение в ветку
                welcome_embed = discord.Embed(
                    title="👋 Добро пожаловать!",
                    description="Доброго времени суток! Вы попали в ТП (Торговую Площадку).",
                    color=discord.Color.green()
                )

                welcome_embed.add_field(
                    name="📢 Как подать объявление?",
                    value="Чтобы создать объявление, перейдите в канал <#1455285915382714420> и напишите команду:\n`/tp`",
                    inline=False
                )

                welcome_embed.add_field(
                    name="📋 Правила размещения:",
                    value="• Четко опишите товар/услугу\n• Укажите цену\n• Добавьте контактную информацию\n• Соблюдайте правила сервера",
                    inline=False
                )

                welcome_embed.set_footer(text=f"Ветка: {thread_name} | Создана автоматически")

                # Отправляем Embed в ветку
                await thread.send(embed=welcome_embed)

                # Можно также отправить текстовое сообщение
                await thread.send(
                    "💡 **Быстрая инструкция:**\n"
                    "1. Перейдите в канал <#1455285915382714420>\n"
                    "2. Напишите `/tp`\n"
                    "3. Следуйте инструкциям бота\n\n"
                    "🛡️ **Безопасность:** Все сделки на вашей ответственности!"
                )

                # Не удаляем основное сообщение, чтобы ветка не удалилась
                # Можно его отредактировать
                await temp_message.edit(content= thread.mention)

                created_threads.append(thread)

                # Небольшая задержка, чтобы не превысить лимиты Discord
                if i % 5 == 0:  # После каждых 5 веток
                    await asyncio.sleep(1)

            except discord.HTTPException as e:
                failed_threads.append(f"Ветка #{i}: {str(e)[:50]}")
            except Exception as e:
                failed_threads.append(f"Ветка #{i}: {str(e)[:50]}")

        # Создаем embed с результатами
        result_embed = discord.Embed(
            title="✅ Создание веток завершено",
            color=discord.Color.green() if not failed_threads else discord.Color.orange()
        )

        if created_threads:
            threads_list = "\n".join([f"• {thread.mention} ({thread.name})" for thread in created_threads[:10]])
            if len(created_threads) > 10:
                threads_list += f"\n*...и еще {len(created_threads) - 10} веток*"

            result_embed.add_field(
                name=f"✅ Успешно создано: {len(created_threads)}",
                value=threads_list,
                inline=False
            )

        if failed_threads:
            failed_list = "\n".join(failed_threads[:5])
            if len(failed_threads) > 5:
                failed_list += f"\n*...и еще {len(failed_threads) - 5} ошибок*"

            result_embed.add_field(
                name=f"❌ Ошибок: {len(failed_threads)}",
                value=failed_list,
                inline=False
            )

        # Добавляем статистику
        result_embed.add_field(
            name="📊 Статистика",
            value=f"**Канал:** {channel.mention}\n"
                  f"**Запрошено:** {amount} веток\n"
                  f"**Создано:** {len(created_threads)} из {amount}\n"
                  f"**Префикс:** {prefix}",
            inline=False
        )

        result_embed.set_footer(text=f"Команда выполнена: {ctx.author}")

        await ctx.send(embed=result_embed, ephemeral=True)

    @commands.hybrid_command(
        name="veh2",
        description="Создать ветки через webhook с приветственным сообщением"
    )
    @commands.has_permissions(manage_threads=True, manage_webhooks=True)
    @discord.app_commands.describe(
        channel="Канал для создания веток",
        amount="Количество веток (1-100)",
        prefix="Префикс для названий"
    )
    async def veh2_command(self, ctx, channel: discord.TextChannel, amount: int = 1, prefix: str = "Сервер"):
        """Создает ветки через webhook с Embed сообщением"""

        # Проверка прав бота
        bot_member = channel.guild.get_member(self.bot.user.id)
        required_perms = [
            channel.permissions_for(bot_member).create_public_threads,
            channel.permissions_for(bot_member).manage_webhooks,
            channel.permissions_for(bot_member).manage_messages,
            channel.permissions_for(bot_member).send_messages_in_threads
        ]

        if not all(required_perms):
            await ctx.send(
                "❌ У бота недостаточно прав! Нужны:\n"
                "• Создание публичных веток\n"
                "• Управление вебхуками\n"
                "• Управление сообщениями\n"
                "• Отправка сообщений в ветках",
                ephemeral=True
            )
            return

        # Ограничения
        if amount < 1:
            await ctx.send("❌ Количество должно быть больше 0!", ephemeral=True)
            return
        if amount > 100:
            await ctx.send("⚠️ Установлено ограничение в 100 веток.", ephemeral=True)
            amount = 100

        # Создаем вебхук
        try:
            webhook = await channel.create_webhook(
                name="Ветко-генератор",
                reason=f"Создание веток командой {ctx.author}"
            )
        except:
            # Пробуем найти существующий вебхук
            webhooks = await channel.webhooks()
            if webhooks:
                webhook = webhooks[0]
            else:
                await ctx.send("❌ Не удалось создать/найти вебхук!", ephemeral=True)
                return

        # Отправляем начальное сообщение
        progress_embed = discord.Embed(
            title="🔄 Создание веток",
            description=f"Создаю **{amount}** веток в {channel.mention}...",
            color=discord.Color.blue()
        )
        progress_embed.add_field(name="Прогресс", value="0%", inline=True)
        progress_msg = await ctx.send(embed=progress_embed, ephemeral=True)

        # Создаем ветки
        created_threads = []

        for i in range(1, amount + 1):
            try:
                thread_name = f"{prefix} #{i}"

                # Отправляем сообщение через webhook
                message = await webhook.send(
                    content=f"**Ветка:** {thread_name}",
                    username="Система",
                    wait=True
                )

                # Создаем ветку
                thread = await message.create_thread(
                    name=thread_name,
                    auto_archive_duration=1440,
                    reason=f"Автоматическое создание #{i}"
                )

                # Отправляем Embed в ветку
                welcome_embed = discord.Embed(
                    title="👋 Добро пожаловать в ТП!",
                    description="Доброго времени суток! Вы попали в Торговую Площадку.",
                    color=0x57F287  # Зеленый цвет Discord
                )

                welcome_embed.add_field(
                    name="📢 Как подать объявление?",
                    value="Чтобы создать объявление, перейдите в канал <#1455285915382714420> и напишите команду:\n```/tp```",
                    inline=False
                )

                welcome_embed.add_field(
                    name="💡 Полезная информация:",
                    value="• Указывайте четкое описание товара\n• Добавляйте фотографии\n• Отвечайте на вопросы покупателей\n• Соблюдайте правила сервера",
                    inline=False
                )

                welcome_embed.set_footer(text=f"Ветка: {thread_name}")

                await thread.send(embed=welcome_embed)

                created_threads.append(thread)

                # Обновляем прогресс каждые 10 веток
                if i % 10 == 0 or i == amount:
                    progress = int((i / amount) * 100)
                    progress_embed = discord.Embed(
                        title="🔄 Прогресс создания",
                        description=f"Создано: **{i}/{amount}** веток",
                        color=discord.Color.blue()
                    )
                    progress_embed.add_field(name="Прогресс", value=f"{progress}%", inline=True)
                    progress_embed.add_field(name="Создано", value=f"{len(created_threads)}", inline=True)
                    await progress_msg.edit(embed=progress_embed)

                # Задержка для избежания лимитов
                await asyncio.sleep(0.3)

            except Exception as e:
                continue

        # Удаляем вебхук
        try:
            await webhook.delete()
        except:
            pass

        # Финальное сообщение
        final_embed = discord.Embed(
            title="✅ Ветки созданы успешно!",
            description=f"Создано **{len(created_threads)}** веток в {channel.mention}",
            color=discord.Color.green()
        )

        # Показываем первые 5 веток
        if created_threads:
            sample = "\n".join([f"• {thread.mention}" for thread in created_threads[:5]])
            if len(created_threads) > 5:
                sample += f"\n*...и еще {len(created_threads) - 5} веток*"

            final_embed.add_field(name="Созданные ветки:", value=sample, inline=False)

        final_embed.add_field(
            name="📝 Содержание веток:",
            value="В каждой ветке автоматически добавлено приветственное сообщение с инструкцией по использованию ТП.",
            inline=False
        )

        final_embed.set_footer(text=f"Выполнил: {ctx.author}")

        await progress_msg.edit(embed=final_embed)


async def setup(bot):
    await bot.add_cog(ThreadCreator(bot))