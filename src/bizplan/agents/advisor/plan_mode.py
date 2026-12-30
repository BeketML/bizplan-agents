from strands import tool

# The user opens the plan mode in the client. The names of the buttons must match its interface.
INSTRUCTIONS = {
    "en": "Click the “Tools” widget in the bottom-left corner of the text input field "
    "and select “Create a Business Plan”.",
    "kk": "Мәтін енгізу өрісінің төменгі сол жақ бұрышындағы «Құралдар» виджетін басып, "
    "«Бизнес-жоспар құру» пәрменін таңдаңыз.",
    "ru": "Нажмите в нижнем левом углу в поле ввода текста виджет «Инструменты» и выберите «Создать бизнес-план».",
}


@tool(
    name="explain_plan_mode",
    description="Tells the user how to open the plan mode. Use it for everything about business plans "
    "and for information about the user's own business or idea. "
    "language is the language of the message: kk, ru or en.",
)
def explain_plan_mode(language: str) -> str:
    return INSTRUCTIONS.get(language, INSTRUCTIONS["ru"])
