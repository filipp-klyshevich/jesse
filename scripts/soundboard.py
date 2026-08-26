import winsound


# ====================================================================================================
#  Funny sounds, not very useful tbh
# ====================================================================================================


def play_sound(name):
	winsound.PlaySound("assets/" + name, winsound.SND_FILENAME | winsound.SND_ASYNC,)

def whenCaptcha():
	play_sound("captcha.wav")

def whenSwitchingPages():
	play_sound("move.wav")

def whenIdle():
	play_sound("idle.wav")

def whenClankerFails():
	play_sound("clanker_smack.wav")

def whenBadJob():
	play_sound("faaah.wav")

def whenGoodJob():
	play_sound("heheheha.wav")
