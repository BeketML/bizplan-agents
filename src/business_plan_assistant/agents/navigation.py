from strands import tool

# The client starts the business plan agent. The names of the buttons must match its interface.
INSTRUCTIONS = {
    "en": "Click the “Tools” widget in the bottom-left corner of the text input field "
    "and select “Create a Business Plan”.",
    "kk": "Мәтін енгізу өрісінің төменгі сол жақ бұрышындағы «Құралдар» виджетін басып, "
    "«Бизнес-жоспар құру» пәрменін таңдаңыз.",
    "ru": "Нажмите в нижнем левом углу в поле ввода текста виджет «Инструменты» и выберите «Создать бизнес-план».",
}


@tool(
    name="business_plan_manager",
    description="Tells the user how to open the business plan mode. Use it for everything about business plans "
    "and for information about the user's own business or idea. "
    "language_code is the language of the question: kk, ru or en.",
)
def open_business_plan_mode(language_code: str) -> str:
    return INSTRUCTIONS.get(language_code, INSTRUCTIONS["ru"])
