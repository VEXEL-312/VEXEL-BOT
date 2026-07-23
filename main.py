import os
import discord
from discord.ext import commands

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
  print(f"로그인 완료: {bot.user.name}")
  try:
    synced = await bot.tree.sync()
    print(f"슬래시 명령어 {len(synced)}개 동기화 완료")
  except Exception as e:
    print(e)


# --- [모달] 계좌이체 충전 입력 폼 ---
class DepositModal(discord.ui.Modal, title="계좌이체 충전"):

  depositor_name = discord.ui.TextInput(
      label="입금자명",
      placeholder="입금하신 성함을 입력해주세요",
      required=True,
      max_length=20,
  )
  deposit_amount = discord.ui.TextInput(
      label="입금할 금액",
      placeholder="숫자만 입력해주세요 (예: 10000)",
      required=True,
      max_length=10,
  )

  async def on_submit(self, interaction: discord.Interaction):
    name = self.depositor_name.value
    amount = self.deposit_amount.value

    embed = discord.Embed(
        title="✅ 충전 신청이 완료되었습니다",
        description=(
            f"입금자명: **{name}**\n신청 금액: **{amount}원**\n\n확인 후"
            " 처리됩니다."
        ),
        color=discord.Color.green(),
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)


# --- [뷰] 충전 수단 선택 버튼 ---
class ChargeSelectView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="계좌이체", style=discord.ButtonStyle.blurple, custom_id="bank_transfer"
  )
  async def bank_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_modal(DepositModal())

  @discord.ui.button(
      label="코인충전", style=discord.ButtonStyle.gray, custom_id="coin_charge"
  )
  async def coin_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_message(
        "코인 충전 기능은 준비 중입니다.", ephemeral=True
    )


# --- [뷰] 메인 자판기 버튼 4개 ---
class MainShopView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)

  @discord.ui.button(
      label="제품", style=discord.ButtonStyle.blurple, custom_id="shop_product"
  )
  async def product_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    embed = discord.Embed(
        title="🛒 제품 목록",
        description="구매 가능한 상품 목록입니다.",
        color=discord.Color.blurple(),
    )
    embed.add_field(
        name="1️⃣ 프리미엄 역할", value="가격: 10,000원", inline=False
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

  @discord.ui.button(
      label="충전", style=discord.ButtonStyle.blurple, custom_id="shop_charge"
  )
  async def charge_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    embed = discord.Embed(
        title="💳 충전 수단 선택",
        description=(
            "원하시는 충전 수단을 선택해주세요.\n계좌: [여기에 은행/계좌번호"
            " 입력]"
        ),
        color=discord.Color.blurple(),
    )
    await interaction.response.send_message(
        embed=embed, view=ChargeSelectView(), ephemeral=True
    )

  @discord.ui.button(
      label="정보", style=discord.ButtonStyle.blurple, custom_id="shop_info"
  )
  async def info_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    embed = discord.Embed(title="👤 내 정보", color=discord.Color.blurple())
    embed.add_field(
        name="",
        value=(
            f"• 닉네임: `{interaction.user.name}`\n• 보유금액: `0원`\n•"
            " 누적금액: `0원`\n• 포인트 잔액: `0원`\n• 적용된 등급: `일반`"
        ),
        inline=False,
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

  @discord.ui.button(
      label="구매", style=discord.ButtonStyle.blurple, custom_id="shop_buy"
  )
  async def buy_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await interaction.response.send_message(
        "구매할 상품을 선택해주세요.", ephemeral=True
    )


# --- 자판기 설치 명령어 (안내 문구 수정됨) ---
@bot.tree.command(name="자판기설치", description="메인 자판기 패널을 설치합니다.")
async def setup_shop(interaction: discord.Interaction):
  if not interaction.user.guild_permissions.administrator:
    await interaction.response.send_message(
        "관리자만 사용할 수 있는 명령어입니다.", ephemeral=True
    )
    return

  embed = discord.Embed(
      title="VEXEL 상점",
      description=(
          "아래 버튼으로 이용해주세요\n수동 충전이나 문의는 관리자(개인"
          " 메시지)로 와주세요!"
      ),
      color=discord.Color.dark_theme(),
  )
  await interaction.channel.send(embed=embed, view=MainShopView())
  await interaction.response.send_message(
      "자판기 패널이 설치되었습니다!", ephemeral=True
  )


# 봇 실행
bot.run(os.environ.get("MTUyOTY5NDc1NTA2MjE1MzMwNw.GBP8uA.e9QSTmgTi7DxMuZBQ84y3lK2l5142G3Je42A4I"))
