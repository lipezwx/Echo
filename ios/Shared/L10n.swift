import Foundation

/// Echo's words in Portuguese and Spanish. English is the source: anything missing stays in English.
/// Same choices as the desktop app (Settings › Language).
func tr(_ s: String, _ args: CVarArg...) -> String {
    let lang = Shared.defaults.string(forKey: "ui") ?? "en"
    let t = (lang == "pt" ? L10n.pt : lang == "es" ? L10n.es : [:])[s] ?? s
    return args.isEmpty ? t : String(format: t, arguments: args)
}

func cardCount(_ n: Int) -> String { n == 1 ? tr("%d card", n) : tr("%d cards", n) }

enum L10n {
    static let languages: [(name: String, code: String)] = [("English", "en"), ("Português", "pt"), ("Español", "es")]

    static let pt: [String: String] = [
        "Today": "Hoje", "Talk": "Falar", "Cards": "Cards", "Settings": "Ajustes",
        "Good morning": "Bom dia", "Good afternoon": "Boa tarde", "Good evening": "Boa noite",
        "Card of the day": "Card do dia", "Question": "Pergunta", "Answer": "Resposta",
        "Tap to see the answer": "Toque para ver a resposta", "Tap to see the question": "Toque para ver a pergunta",
        "Swipe for another card": "Deslize para outro card", "Test yourself": "Teste-se", "Why it's true": "Por que é verdade",
        "Your notes": "Suas anotações", "Make my first card": "Fazer meu primeiro card",
        "No cards yet": "Nenhum card ainda", "Say something you want to remember and Echo turns it into a flashcard.":
            "Fale algo que você quer lembrar e o Echo transforma em flashcard.",
        "%d card": "%d card", "%d cards": "%d cards", "%d-day streak": "%d dias seguidos",
        "Talk to Echo": "Fale com o Echo", "Hold the ghost to talk, or tap to start and stop.": "Segure o fantasma para falar, ou toque para começar e parar.",
        "Listening…": "Ouvindo…", "Thinking…": "Pensando…", "Or type here": "Ou digite aqui", "Send": "Enviar",
        "Let go to stop": "Solte para parar", "Tap to stop": "Toque para parar",
        "Microphone is off": "Microfone desligado", "Allow the microphone and speech recognition in Settings to talk to Echo. You can still type.":
            "Permita o microfone e o reconhecimento de fala nos Ajustes para falar com o Echo. Você ainda pode digitar.",
        "Open Settings": "Abrir Ajustes", "%d cards saved": "%d cards salvos", "Card saved in %@": "Card salvo em %@", "See them": "Ver",
        "My cards": "Meus cards", "All cards": "Todos os cards", "Pick a deck to see its cards": "Escolha um baralho para ver os cards",
        "Search your cards": "Buscar nos seus cards", "Sort": "Ordenar", "Newest first": "Mais novos primeiro", "Oldest first": "Mais antigos primeiro",
        "A to Z": "De A a Z", "Least reviewed": "Menos revisados", "Open": "Abrir", "Move to": "Mover para", "New category…": "Nova categoria…",
        "Delete": "Apagar", "Delete this card?": "Apagar este card?", "Cancel": "Cancelar", "Category": "Categoria", "Course": "Disciplina",
        "Name": "Nome", "Move": "Mover", "Nothing found": "Nada encontrado", "Try another word.": "Tente outra palavra.",
        "General": "Geral", "Unsorted": "Sem categoria", "Made by %@": "Feito por %@", "Done": "OK", "Deleted": "Apagado", "Undo": "Desfazer",
        "You and Echo": "Você e o Echo", "Language": "Idioma", "Echo is for": "O Echo é para", "Personal study": "Estudo pessoal", "University": "Faculdade",
        "Smart cards": "Cards inteligentes", "Engine": "Motor", "Automatic": "Automático", "On this iPhone": "Neste iPhone",
        "Simple cards, no AI": "Cards simples, sem IA",
        "Apple Intelligence is ready. Cards are made on this iPhone, offline and private.": "A Apple Intelligence está pronta. Os cards são feitos neste iPhone, offline e com privacidade.",
        "Apple Intelligence isn't available on this iPhone, or is still getting ready. Add a key below, or Echo makes simple cards from your own words.":
            "A Apple Intelligence não está disponível neste iPhone, ou ainda está se preparando. Adicione uma chave abaixo, ou o Echo faz cards simples com suas próprias palavras.",
        "Your AI subscription": "Sua assinatura de IA", "API key": "Chave de API", "Paste key": "Colar chave", "Get a key": "Pegar uma chave",
        "Connected · %@": "Conectado · %@", "Checking…": "Verificando…", "That key didn't work.": "Essa chave não funcionou.", "Remove": "Remover",
        "On iPhone, Claude, ChatGPT and Gemini connect with an API key from each company. Pro, Plus and Gemini plans don't include one; their apps can't be signed into from other apps. The key stays in your iPhone's Keychain.":
            "No iPhone, o Claude, o ChatGPT e o Gemini conectam com uma chave de API de cada empresa. Os planos Pro, Plus e Gemini não incluem uma; não dá para entrar nos apps deles por outros apps. A chave fica no Keychain do seu iPhone.",
        "Daily card": "Card do dia", "Remind me every day": "Lembrar todo dia", "Time": "Horário",
        "Home Screen widget": "Widget na Tela de Início", "Touch and hold your Home Screen, tap Edit, then Add Widget, and pick Echo. It shows today's card and your streak, and you can flip it right there.":
            "Toque e segure na Tela de Início, toque em Editar, depois em Adicionar Widget, e escolha o Echo. Ele mostra o card de hoje e sua sequência, e dá para virar o card ali mesmo.",
        "Motion": "Movimento", "Motion effects": "Efeitos de movimento", "Organize": "Organizar", "The AI groups them by topic": "A IA agrupa por assunto",
        "I sort them myself": "Eu separo eu mesmo", "Import from Echo for desktop": "Importar do Echo para computador", "Export my cards": "Exportar meus cards",
        "Show the welcome again": "Mostrar as boas-vindas de novo", "About": "Sobre", "Version": "Versão",
        "Welcome to Echo": "Boas-vindas ao Echo", "Say what you want to remember. Echo turns it into flashcards, and brings one back every day.":
            "Fale o que você quer lembrar. O Echo transforma em flashcards e traz um de volta todo dia.",
        "Get started": "Começar", "Make Echo yours": "Deixe o Echo do seu jeito", "Your main language": "Seu idioma principal",
        "What are you studying for?": "Para que você está estudando?",
        "Anything you're curious about, in plain words.": "Qualquer coisa que te dê curiosidade, em palavras simples.",
        "Classes and exams, grouped by course.": "Aulas e provas, agrupadas por disciplina.", "Start using Echo": "Começar a usar o Echo",
        "Tap him for a boo!": "Toque nele para um bu!", "Your card is waiting": "Seu card está esperando", "Flip": "Virar",
        "Show answer": "Ver resposta", "Show question": "Ver pergunta", "Open Echo to make your first card": "Abra o Echo para fazer seu primeiro card",
        "Today's card": "Card de hoje", "Echo is ready with today's card 👻": "O Echo tem o card de hoje 👻",
        "Imported %d cards": "%d cards importados", "Couldn't read that file": "Não deu para ler esse arquivo",
        "One card a day, with your streak. Flip it right on your Home Screen.": "Um card por dia, com sua sequência. Vire ele direto na Tela de Início.",
        "Tap Flip to see the answer": "Toque em Virar para ver a resposta", "Another": "Outro",
    ]

    static let es: [String: String] = [
        "Today": "Hoy", "Talk": "Hablar", "Cards": "Tarjetas", "Settings": "Ajustes",
        "Good morning": "Buenos días", "Good afternoon": "Buenas tardes", "Good evening": "Buenas noches",
        "Card of the day": "Tarjeta del día", "Question": "Pregunta", "Answer": "Respuesta",
        "Tap to see the answer": "Toca para ver la respuesta", "Tap to see the question": "Toca para ver la pregunta",
        "Swipe for another card": "Desliza para otra tarjeta", "Test yourself": "Ponte a prueba", "Why it's true": "Por qué es cierto",
        "Your notes": "Tus notas", "Make my first card": "Hacer mi primera tarjeta",
        "No cards yet": "Aún no hay tarjetas", "Say something you want to remember and Echo turns it into a flashcard.":
            "Di algo que quieras recordar y Echo lo convierte en una tarjeta.",
        "%d card": "%d tarjeta", "%d cards": "%d tarjetas", "%d-day streak": "%d días seguidos",
        "Talk to Echo": "Habla con Echo", "Hold the ghost to talk, or tap to start and stop.": "Mantén el fantasma para hablar, o toca para empezar y parar.",
        "Listening…": "Escuchando…", "Thinking…": "Pensando…", "Or type here": "O escribe aquí", "Send": "Enviar",
        "Let go to stop": "Suelta para parar", "Tap to stop": "Toca para parar",
        "Microphone is off": "El micrófono está apagado", "Allow the microphone and speech recognition in Settings to talk to Echo. You can still type.":
            "Permite el micrófono y el reconocimiento de voz en Ajustes para hablar con Echo. Aún puedes escribir.",
        "Open Settings": "Abrir Ajustes", "%d cards saved": "%d tarjetas guardadas", "Card saved in %@": "Tarjeta guardada en %@", "See them": "Ver",
        "My cards": "Mis tarjetas", "All cards": "Todas las tarjetas", "Pick a deck to see its cards": "Elige un mazo para ver sus tarjetas",
        "Search your cards": "Buscar en tus tarjetas", "Sort": "Ordenar", "Newest first": "Más nuevas primero", "Oldest first": "Más antiguas primero",
        "A to Z": "De la A a la Z", "Least reviewed": "Menos repasadas", "Open": "Abrir", "Move to": "Mover a", "New category…": "Nueva categoría…",
        "Delete": "Borrar", "Delete this card?": "¿Borrar esta tarjeta?", "Cancel": "Cancelar", "Category": "Categoría", "Course": "Asignatura",
        "Name": "Nombre", "Move": "Mover", "Nothing found": "No se encontró nada", "Try another word.": "Prueba otra palabra.",
        "General": "General", "Unsorted": "Sin categoría", "Made by %@": "Hecha por %@", "Done": "Listo", "Deleted": "Borrada", "Undo": "Deshacer",
        "You and Echo": "Tú y Echo", "Language": "Idioma", "Echo is for": "Echo es para", "Personal study": "Estudio personal", "University": "Universidad",
        "Smart cards": "Tarjetas inteligentes", "Engine": "Motor", "Automatic": "Automático", "On this iPhone": "En este iPhone",
        "Simple cards, no AI": "Tarjetas sencillas, sin IA",
        "Apple Intelligence is ready. Cards are made on this iPhone, offline and private.": "Apple Intelligence está lista. Las tarjetas se hacen en este iPhone, sin conexión y en privado.",
        "Apple Intelligence isn't available on this iPhone, or is still getting ready. Add a key below, or Echo makes simple cards from your own words.":
            "Apple Intelligence no está disponible en este iPhone, o aún se está preparando. Añade una clave abajo, o Echo hace tarjetas sencillas con tus propias palabras.",
        "Your AI subscription": "Tu suscripción de IA", "API key": "Clave de API", "Paste key": "Pegar clave", "Get a key": "Conseguir una clave",
        "Connected · %@": "Conectado · %@", "Checking…": "Comprobando…", "That key didn't work.": "Esa clave no funcionó.", "Remove": "Quitar",
        "On iPhone, Claude, ChatGPT and Gemini connect with an API key from each company. Pro, Plus and Gemini plans don't include one; their apps can't be signed into from other apps. The key stays in your iPhone's Keychain.":
            "En iPhone, Claude, ChatGPT y Gemini se conectan con una clave de API de cada empresa. Los planes Pro, Plus y Gemini no incluyen una; no se puede iniciar sesión en sus apps desde otras apps. La clave se queda en el Llavero de tu iPhone.",
        "Daily card": "Tarjeta del día", "Remind me every day": "Recordarme cada día", "Time": "Hora",
        "Home Screen widget": "Widget en la pantalla de inicio", "Touch and hold your Home Screen, tap Edit, then Add Widget, and pick Echo. It shows today's card and your streak, and you can flip it right there.":
            "Mantén pulsada la pantalla de inicio, toca Editar, luego Añadir widget, y elige Echo. Muestra la tarjeta de hoy y tu racha, y puedes girarla ahí mismo.",
        "Motion": "Movimiento", "Motion effects": "Efectos de movimiento", "Organize": "Organizar", "The AI groups them by topic": "La IA las agrupa por tema",
        "I sort them myself": "Las ordeno yo", "Import from Echo for desktop": "Importar desde Echo para ordenador", "Export my cards": "Exportar mis tarjetas",
        "Show the welcome again": "Ver la bienvenida otra vez", "About": "Acerca de", "Version": "Versión",
        "Welcome to Echo": "Te damos la bienvenida a Echo", "Say what you want to remember. Echo turns it into flashcards, and brings one back every day.":
            "Di lo que quieras recordar. Echo lo convierte en tarjetas y te trae una cada día.",
        "Get started": "Empezar", "Make Echo yours": "Haz tuyo a Echo", "Your main language": "Tu idioma principal",
        "What are you studying for?": "¿Para qué estudias?",
        "Anything you're curious about, in plain words.": "Cualquier cosa que te dé curiosidad, en palabras sencillas.",
        "Classes and exams, grouped by course.": "Clases y exámenes, agrupadas por asignatura.", "Start using Echo": "Empezar a usar Echo",
        "Tap him for a boo!": "¡Tócalo para un bu!", "Your card is waiting": "Tu tarjeta te espera", "Flip": "Girar",
        "Show answer": "Ver respuesta", "Show question": "Ver pregunta", "Open Echo to make your first card": "Abre Echo para hacer tu primera tarjeta",
        "Today's card": "Tarjeta de hoy", "Echo is ready with today's card 👻": "Echo tiene la tarjeta de hoy 👻",
        "Imported %d cards": "%d tarjetas importadas", "Couldn't read that file": "No se pudo leer ese archivo",
        "One card a day, with your streak. Flip it right on your Home Screen.": "Una tarjeta al día, con tu racha. Dale la vuelta en tu pantalla de inicio.",
        "Tap Flip to see the answer": "Toca Girar para ver la respuesta", "Another": "Otra",
    ]
}
