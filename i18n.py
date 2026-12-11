"""Echo's words in Portuguese and Spanish. English is the source: anything missing here stays in English."""

UI_LANGS = [("English", "en"), ("Português", "pt"), ("Español", "es")]

PT = {
    # tabs and toolbar
    "Today": "Hoje", "New card": "Novo card", "My cards": "Meus cards", "Settings": "Ajustes",
    "●  Record": "●  Gravar", "Stop": "Parar", "Keep Echo above other windows": "Manter o Echo acima das outras janelas",
    "Shortcuts and gestures  (?)": "Atalhos e gestos  (?)", "Close  ·  Minimize  ·  Maximize  ·  Fold the panel": "Fechar  ·  Minimizar  ·  Maximizar  ·  Recolher o painel",
    # today
    "Question": "Pergunta", "Answer": "Resposta", "Click or press Space to see the answer": "Clique ou aperte Espaço para ver a resposta",
    "Click or press Space to see the question": "Clique ou aperte Espaço para ver a pergunta",
    "Welcome to Echo": "Boas-vindas ao Echo",
    "Say something you want to remember. Echo turns it into a flashcard, and shows you one card every day so it sticks.":
        "Fale algo que você quer lembrar. O Echo transforma em flashcard e mostra um card por dia para fixar.",
    "Answer in your head, then click or press 1, 2 or 3 to check.": "Responda de cabeça, depois clique ou aperte 1, 2 ou 3 para conferir.",
    "Make my first card": "Fazer meu primeiro card", "Show me another card  →": "Mostrar outro card  →", "→ or N": "→ ou N",
    "Test yourself": "Teste-se", "Why it's true": "Por que é verdade", "Your notes": "Suas anotações", "Card of the day": "Card do dia",
    # library
    "Click to flip · double-click to open · right-click to move · arrows to move around":
        "Clique para virar · duplo clique para abrir · botão direito para mover · setas para navegar",
    "Nothing here yet. Talk to Echo in New card and your flashcards show up here.":
        "Nada aqui ainda. Fale com o Echo em Novo card e seus flashcards aparecem aqui.",
    "Nothing found. Try another word.": "Nada encontrado. Tente outra palavra.", "Category": "Categoria", "Course": "Disciplina",
    "Make a card": "Fazer um card", "Delete card": "Apagar card", "←  All cards": "←  Todos os cards", "All": "Todos",
    "Search your cards   /": "Buscar nos seus cards   /", "Open the whole card": "Abrir o card inteiro", "You can undo this": "Dá para desfazer",
    "Click to flip  ·  double-click to open  ·  right-click to move or delete": "Clique para virar  ·  duplo clique para abrir  ·  botão direito para mover ou apagar",
    "Pick a category, or type a new one and press Enter": "Escolha uma categoria ou digite uma nova e aperte Enter",
    "Pick a course, or type a new one and press Enter": "Escolha uma disciplina ou digite uma nova e aperte Enter",
    "Open": "Abrir", "Move to": "Mover para", "New category…": "Nova categoria…", "New course…": "Nova disciplina…", "Delete": "Apagar",
    "Name of the category:": "Nome da categoria:", "Name of the course:": "Nome da disciplina:", "My cards ": "Meus cards ",
    "Esc": "Esc", "Undo": "Desfazer", "General": "Geral", "Unsorted": "Sem categoria",
    # capture
    "Talk to Echo": "Fale com o Echo", "Send": "Enviar", "Thinking…": "Pensando…",
    "Say what you want to remember, even several things at once, and Echo makes the cards. ":
        "Fale o que você quer lembrar, até várias coisas de uma vez, e o Echo faz os cards. ",
    "You can also ask it to find, open or delete a card, show today's card, or just ask a question.":
        "Você também pode pedir para achar, abrir ou apagar um card, mostrar o card de hoje, ou só fazer uma pergunta.",
    "What you say appears here. You can also type.": "O que você fala aparece aqui. Você também pode digitar.",
    "Click the ghost or hold Space to talk": "Clique no fantasma ou segure Espaço para falar", "Click to talk": "Clique para falar",
    "No microphone found. You can type instead.": "Nenhum microfone encontrado. Você pode digitar.",
    "Couldn't open the microphone. Check it in Settings.": "Não deu para abrir o microfone. Confira em Ajustes.",
    "Writing down what you said…": "Anotando o que você falou…", "Thinking about what you said…": "Pensando no que você falou…",
    "Couldn't understand the audio. Try again or type it.": "Não entendi o áudio. Tente de novo ou digite.",
    "I didn't hear anything. Try again, a bit closer to the mic.": "Não ouvi nada. Tente de novo, mais perto do microfone.",
    "Got it! Fix anything if needed, then press Send.": "Pronto! Corrija se precisar e aperte Enviar.",
    "Listening…": "Ouvindo…", "let go to stop": "solte para parar", "click or press Space to stop": "clique ou aperte Espaço para parar",
    "I couldn't find that card.": "Não achei esse card.", "I'm not sure what to do with that. Try saying it another way.": "Não sei bem o que fazer com isso. Tente dizer de outro jeito.",
    # settings
    "Voice": "Voz", "Window": "Janela", "Help": "Ajuda", "Smart cards": "Cards inteligentes", "Your cards": "Seus cards", "Daily card": "Card do dia",
    "You and Echo": "Você e o Echo", "Echo is for": "O Echo é para", "Language": "Idioma",
    "Microphone": "Microfone", "Language you speak": "Idioma que você fala", "System default": "Padrão do sistema", "Detect automatically": "Detectar automaticamente",
    "AI decides what to do": "A IA decide o que fazer",
    "Makes one card per topic, and understands find, open, delete and questions. Off: everything you say becomes one card.":
        "Faz um card por assunto e entende achar, abrir, apagar e perguntas. Desligado: tudo o que você fala vira um card.",
    "Voice works offline, right on this computer.": "A voz funciona offline, aqui neste computador.",
    "Frosted glass": "Vidro fosco", "Blurs what's behind Echo.": "Desfoca o que está atrás do Echo.",
    "Motion effects": "Efeitos de movimento", "Card flips, page slides and drifting ghosts. Turn off for a calmer, lighter Echo.":
        "Cards que viram, páginas que deslizam e fantasmas flutuando. Desligue para um Echo mais calmo e leve.",
    "Server address": "Endereço do servidor", "Key": "Chave", "Model": "Modelo", "Engine": "Motor", "Show": "Mostrar", "Hide": "Ocultar",
    "Advanced": "Avançado", "Hide advanced": "Ocultar avançado", "Save": "Salvar", "Paste your NVIDIA key": "Cole sua chave NVIDIA",
    "Get a free key at <a style='color:#ffffff' href='https://build.nvidia.com'>build.nvidia.com</a>":
        "Pegue uma chave grátis em <a style='color:#ffffff' href='https://build.nvidia.com'>build.nvidia.com</a>",
    "Model name from build.nvidia.com, like mistralai/mistral-large": "Nome do modelo em build.nvidia.com, como mistralai/mistral-large",
    "The built-in AI runs on this computer, so cards are always smart, even offline. With NVIDIA, if it doesn't answer, the built-in AI steps in.":
        "A IA embutida roda neste computador, então os cards são sempre inteligentes, mesmo offline. Com a NVIDIA, se ela não responder, a IA embutida assume.",
    "NVIDIA  ·  bigger models, needs a free key": "NVIDIA  ·  modelos maiores, precisa de chave grátis", "Your own model…": "Seu próprio modelo…",
    "Organize": "Organizar", "The AI groups them by topic": "A IA agrupa por assunto", "I sort them into my own categories": "Eu separo em categorias minhas",
    "The AI groups them by course": "A IA agrupa por disciplina", "I sort them into my own courses": "Eu separo nas minhas disciplinas",
    "Either way, right-click a card in My cards to move it. Categories you pick yourself always stay.":
        "De qualquer jeito, clique com o botão direito num card em Meus cards para movê-lo. As categorias que você escolhe sempre ficam.",
    "Sort all my cards with AI now": "Organizar todos os cards com IA agora",
    "When you log in": "Quando você entra no computador", "Off": "Desligado", "Open Echo on today's card": "Abrir o Echo no card de hoje",
    "Send today's card as a notification": "Mandar o card de hoje como notificação", "Show the notification now": "Mostrar a notificação agora",
    "Keep Echo in the tray": "Manter o Echo na bandeja", "Keep Echo in the menu bar": "Manter o Echo na barra de menus",
    "Closing the window keeps Echo running quietly, so it can show each new day's card.":
        "Fechar a janela mantém o Echo rodando em silêncio, para mostrar o card de cada novo dia.",
    "Shortcuts and gestures": "Atalhos e gestos", "Show the welcome again": "Mostrar as boas-vindas de novo",
    "Personal study": "Estudo pessoal", "University": "Faculdade",
    # toasts
    "Saved": "Salvo", "Saved. Add a key, or the built-in AI is used": "Salvo. Adicione uma chave, senão a IA embutida é usada",
    "Card saved": "Card salvo", "Card is back": "O card voltou", "No cards to sort yet": "Ainda não há cards para organizar",
    "Sorting your cards…": "Organizando seus cards…", "The AI couldn't sort them. Try again later": "A IA não conseguiu organizar. Tente mais tarde",
    "The AI couldn't answer, so I made a simple card": "A IA não respondeu, então fiz um card simples",
    "Cards grouped by AI topic": "Cards agrupados por assunto pela IA", "Couldn't set Echo to start at login": "Não deu para iniciar o Echo junto com o sistema",
    "Daily card is off": "Card do dia desligado", "Echo will open with today's card when you log in": "O Echo vai abrir com o card de hoje quando você entrar",
    "You'll get today's card as a notification when you log in": "Você vai receber o card de hoje como notificação ao entrar",
    "Small cards": "Cards pequenos", "Medium cards": "Cards médios", "Large cards": "Cards grandes", "Extra large cards": "Cards bem grandes",
    "Click Delete to confirm": "Clique em Apagar para confirmar", "All your cards": "Todos os seus cards",
    "Open Echo to see the answer.": "Abra o Echo para ver a resposta.", "Echo is still here": "O Echo continua aqui",
    "It keeps running in the tray to show each day's card. Quit it from the tray icon.": "Ele continua na bandeja para mostrar o card de cada dia. Feche pelo ícone da bandeja.",
    "Today's card": "Card de hoje", "Talk to Echo ": "Falar com o Echo", "Quit Echo": "Sair do Echo",
    # welcome
    "Say what you want to remember. Echo turns it into flashcards, and brings one back every day.":
        "Fale o que você quer lembrar. O Echo transforma em flashcards e traz um de volta todo dia.",
    "to talk": "para falar", "to switch tabs": "para trocar de aba", "for every shortcut": "para ver todos os atalhos",
    "Get started": "Começar", "or press Enter": "ou aperte Enter", "Continue": "Continuar", "Start using Echo": "Começar a usar o Echo",
    "Make Echo yours": "Deixe o Echo do seu jeito", "Your main language": "Seu idioma principal",
    "Echo speaks it, listens for it and writes your cards in it.": "O Echo fala, escuta e escreve seus cards nesse idioma.",
    "What are you studying for?": "Para que você está estudando?",
    "Anything you're curious about. Friendly cards in plain words, with everyday examples.":
        "Qualquer coisa que te dê curiosidade. Cards simples, com exemplos do dia a dia.",
    "Classes and exams. Precise cards grouped by course, with exam-style questions.":
        "Aulas e provas. Cards precisos agrupados por disciplina, com perguntas no estilo de prova.",
    "You can change both later in Settings.": "Dá para mudar os dois depois em Ajustes.",
    "Hold Space": "Segure Espaço", "Back": "Voltar",
    # shortcuts sheet
    "Everywhere": "Em todo lugar", "Cards": "Cards", "Talking": "Falando", "Mouse and trackpad": "Mouse e trackpad",
    "Go to a tab": "Ir para uma aba", "Next tab": "Próxima aba", "Talk / stop": "Falar / parar", "Search cards": "Buscar cards",
    "Undo delete": "Desfazer exclusão", "Fold the panel": "Recolher o painel", "Hide Echo": "Esconder o Echo", "This list": "Esta lista",
    "Flip": "Virar", "Another card (Today)": "Outro card (Hoje)", "Check an answer": "Conferir uma resposta", "Move between cards": "Andar entre os cards",
    "Delete (undo-able)": "Apagar (dá para desfazer)", "Card size": "Tamanho dos cards", "Talk while held": "Fala enquanto segura",
    "Stop listening": "Parar de ouvir", "Change tab": "Trocar de aba", "Back / forward": "Voltar / avançar", "Maximize": "Maximizar",
    "Close  ·  Esc": "Fechar  ·  Esc", "Hold ghost": "Segurar o fantasma", "Swipe ⇆": "Deslizar ⇆", "Pinch": "Pinça",
    "Side buttons": "Botões laterais", "Double-click bar": "Duplo clique na barra", "Delete": "Apagar", "Enter": "Enter", "Space": "Espaço",
    "Fold / open the panel": "Recolher / abrir o painel", "Maximize / restore": "Maximizar / restaurar",
}

ES = {
    "Today": "Hoy", "New card": "Nueva tarjeta", "My cards": "Mis tarjetas", "Settings": "Ajustes",
    "●  Record": "●  Grabar", "Stop": "Parar", "Keep Echo above other windows": "Mantener Echo encima de otras ventanas",
    "Shortcuts and gestures  (?)": "Atajos y gestos  (?)", "Close  ·  Minimize  ·  Maximize  ·  Fold the panel": "Cerrar  ·  Minimizar  ·  Maximizar  ·  Plegar el panel",
    "Question": "Pregunta", "Answer": "Respuesta", "Click or press Space to see the answer": "Haz clic o pulsa Espacio para ver la respuesta",
    "Click or press Space to see the question": "Haz clic o pulsa Espacio para ver la pregunta", "Welcome to Echo": "Te damos la bienvenida a Echo",
    "Say something you want to remember. Echo turns it into a flashcard, and shows you one card every day so it sticks.":
        "Di algo que quieras recordar. Echo lo convierte en una tarjeta y te muestra una cada día para que se quede.",
    "Answer in your head, then click or press 1, 2 or 3 to check.": "Responde mentalmente y luego haz clic o pulsa 1, 2 o 3 para comprobar.",
    "Make my first card": "Hacer mi primera tarjeta", "Show me another card  →": "Muéstrame otra tarjeta  →", "→ or N": "→ o N",
    "Test yourself": "Ponte a prueba", "Why it's true": "Por qué es cierto", "Your notes": "Tus notas", "Card of the day": "Tarjeta del día",
    "Click to flip · double-click to open · right-click to move · arrows to move around":
        "Clic para girar · doble clic para abrir · clic derecho para mover · flechas para navegar",
    "Nothing here yet. Talk to Echo in New card and your flashcards show up here.":
        "Aún no hay nada. Habla con Echo en Nueva tarjeta y tus tarjetas aparecerán aquí.",
    "Nothing found. Try another word.": "No se encontró nada. Prueba otra palabra.", "Category": "Categoría", "Course": "Asignatura",
    "Make a card": "Hacer una tarjeta", "Delete card": "Borrar tarjeta", "←  All cards": "←  Todas las tarjetas", "All": "Todas",
    "Search your cards   /": "Buscar en tus tarjetas   /", "Open the whole card": "Abrir la tarjeta completa", "You can undo this": "Puedes deshacerlo",
    "Click to flip  ·  double-click to open  ·  right-click to move or delete": "Clic para girar  ·  doble clic para abrir  ·  clic derecho para mover o borrar",
    "Pick a category, or type a new one and press Enter": "Elige una categoría o escribe una nueva y pulsa Enter",
    "Pick a course, or type a new one and press Enter": "Elige una asignatura o escribe una nueva y pulsa Enter",
    "Open": "Abrir", "Move to": "Mover a", "New category…": "Nueva categoría…", "New course…": "Nueva asignatura…", "Delete": "Borrar",
    "Name of the category:": "Nombre de la categoría:", "Name of the course:": "Nombre de la asignatura:",
    "Undo": "Deshacer", "General": "General", "Unsorted": "Sin categoría",
    "Talk to Echo": "Habla con Echo", "Send": "Enviar", "Thinking…": "Pensando…",
    "Say what you want to remember, even several things at once, and Echo makes the cards. ":
        "Di lo que quieras recordar, incluso varias cosas a la vez, y Echo hace las tarjetas. ",
    "You can also ask it to find, open or delete a card, show today's card, or just ask a question.":
        "También puedes pedirle que busque, abra o borre una tarjeta, que muestre la de hoy, o simplemente preguntarle algo.",
    "What you say appears here. You can also type.": "Lo que dices aparece aquí. También puedes escribir.",
    "Click the ghost or hold Space to talk": "Haz clic en el fantasma o mantén Espacio para hablar", "Click to talk": "Haz clic para hablar",
    "No microphone found. You can type instead.": "No se encontró micrófono. Puedes escribir.",
    "Couldn't open the microphone. Check it in Settings.": "No se pudo abrir el micrófono. Revísalo en Ajustes.",
    "Writing down what you said…": "Anotando lo que dijiste…", "Thinking about what you said…": "Pensando en lo que dijiste…",
    "Couldn't understand the audio. Try again or type it.": "No entendí el audio. Inténtalo de nuevo o escríbelo.",
    "I didn't hear anything. Try again, a bit closer to the mic.": "No oí nada. Inténtalo de nuevo, más cerca del micrófono.",
    "Got it! Fix anything if needed, then press Send.": "¡Listo! Corrige lo que haga falta y pulsa Enviar.",
    "Listening…": "Escuchando…", "let go to stop": "suelta para parar", "click or press Space to stop": "haz clic o pulsa Espacio para parar",
    "I couldn't find that card.": "No encontré esa tarjeta.", "I'm not sure what to do with that. Try saying it another way.": "No sé bien qué hacer con eso. Prueba a decirlo de otra forma.",
    "Voice": "Voz", "Window": "Ventana", "Help": "Ayuda", "Smart cards": "Tarjetas inteligentes", "Your cards": "Tus tarjetas", "Daily card": "Tarjeta del día",
    "You and Echo": "Tú y Echo", "Echo is for": "Echo es para", "Language": "Idioma",
    "Microphone": "Micrófono", "Language you speak": "Idioma que hablas", "System default": "Predeterminado del sistema", "Detect automatically": "Detectar automáticamente",
    "AI decides what to do": "La IA decide qué hacer",
    "Makes one card per topic, and understands find, open, delete and questions. Off: everything you say becomes one card.":
        "Hace una tarjeta por tema y entiende buscar, abrir, borrar y preguntas. Apagado: todo lo que digas se vuelve una tarjeta.",
    "Voice works offline, right on this computer.": "La voz funciona sin conexión, en este mismo ordenador.",
    "Frosted glass": "Vidrio esmerilado", "Blurs what's behind Echo.": "Desenfoca lo que hay detrás de Echo.",
    "Motion effects": "Efectos de movimiento", "Card flips, page slides and drifting ghosts. Turn off for a calmer, lighter Echo.":
        "Tarjetas que giran, páginas que se deslizan y fantasmas flotando. Apágalo para un Echo más tranquilo y ligero.",
    "Server address": "Dirección del servidor", "Key": "Clave", "Model": "Modelo", "Engine": "Motor", "Show": "Mostrar", "Hide": "Ocultar",
    "Advanced": "Avanzado", "Hide advanced": "Ocultar avanzado", "Save": "Guardar", "Paste your NVIDIA key": "Pega tu clave de NVIDIA",
    "Get a free key at <a style='color:#ffffff' href='https://build.nvidia.com'>build.nvidia.com</a>":
        "Consigue una clave gratis en <a style='color:#ffffff' href='https://build.nvidia.com'>build.nvidia.com</a>",
    "Model name from build.nvidia.com, like mistralai/mistral-large": "Nombre del modelo en build.nvidia.com, como mistralai/mistral-large",
    "The built-in AI runs on this computer, so cards are always smart, even offline. With NVIDIA, if it doesn't answer, the built-in AI steps in.":
        "La IA integrada funciona en este ordenador, así que las tarjetas siempre son inteligentes, incluso sin conexión. Con NVIDIA, si no responde, entra la IA integrada.",
    "NVIDIA  ·  bigger models, needs a free key": "NVIDIA  ·  modelos más grandes, necesita clave gratis", "Your own model…": "Tu propio modelo…",
    "Organize": "Organizar", "The AI groups them by topic": "La IA las agrupa por tema", "I sort them into my own categories": "Yo las ordeno en mis categorías",
    "The AI groups them by course": "La IA las agrupa por asignatura", "I sort them into my own courses": "Yo las ordeno en mis asignaturas",
    "Either way, right-click a card in My cards to move it. Categories you pick yourself always stay.":
        "En ambos casos, haz clic derecho en una tarjeta en Mis tarjetas para moverla. Las categorías que eliges tú siempre se quedan.",
    "Sort all my cards with AI now": "Ordenar todas mis tarjetas con IA ahora",
    "When you log in": "Al iniciar sesión", "Off": "Apagado", "Open Echo on today's card": "Abrir Echo en la tarjeta de hoy",
    "Send today's card as a notification": "Enviar la tarjeta de hoy como notificación", "Show the notification now": "Mostrar la notificación ahora",
    "Keep Echo in the tray": "Mantener Echo en la bandeja", "Keep Echo in the menu bar": "Mantener Echo en la barra de menús",
    "Closing the window keeps Echo running quietly, so it can show each new day's card.":
        "Cerrar la ventana deja Echo funcionando en silencio, para mostrar la tarjeta de cada nuevo día.",
    "Shortcuts and gestures": "Atajos y gestos", "Show the welcome again": "Ver la bienvenida otra vez",
    "Personal study": "Estudio personal", "University": "Universidad",
    "Saved": "Guardado", "Saved. Add a key, or the built-in AI is used": "Guardado. Añade una clave o se usará la IA integrada",
    "Card saved": "Tarjeta guardada", "Card is back": "La tarjeta volvió", "No cards to sort yet": "Aún no hay tarjetas para ordenar",
    "Sorting your cards…": "Ordenando tus tarjetas…", "The AI couldn't sort them. Try again later": "La IA no pudo ordenarlas. Inténtalo más tarde",
    "The AI couldn't answer, so I made a simple card": "La IA no respondió, así que hice una tarjeta sencilla",
    "Cards grouped by AI topic": "Tarjetas agrupadas por tema con IA", "Couldn't set Echo to start at login": "No se pudo iniciar Echo al encender",
    "Daily card is off": "Tarjeta del día apagada", "Echo will open with today's card when you log in": "Echo se abrirá con la tarjeta de hoy al iniciar sesión",
    "You'll get today's card as a notification when you log in": "Recibirás la tarjeta de hoy como notificación al iniciar sesión",
    "Small cards": "Tarjetas pequeñas", "Medium cards": "Tarjetas medianas", "Large cards": "Tarjetas grandes", "Extra large cards": "Tarjetas muy grandes",
    "All your cards": "Todas tus tarjetas", "Open Echo to see the answer.": "Abre Echo para ver la respuesta.", "Echo is still here": "Echo sigue aquí",
    "It keeps running in the tray to show each day's card. Quit it from the tray icon.": "Sigue en la bandeja para mostrar la tarjeta de cada día. Ciérralo desde el icono de la bandeja.",
    "Today's card": "Tarjeta de hoy", "Quit Echo": "Salir de Echo",
    "Say what you want to remember. Echo turns it into flashcards, and brings one back every day.":
        "Di lo que quieras recordar. Echo lo convierte en tarjetas y te trae una cada día.",
    "to talk": "para hablar", "to switch tabs": "para cambiar de pestaña", "for every shortcut": "para ver todos los atajos",
    "Get started": "Empezar", "or press Enter": "o pulsa Enter", "Continue": "Continuar", "Start using Echo": "Empezar a usar Echo",
    "Make Echo yours": "Haz tuyo a Echo", "Your main language": "Tu idioma principal",
    "Echo speaks it, listens for it and writes your cards in it.": "Echo lo habla, lo escucha y escribe tus tarjetas en él.",
    "What are you studying for?": "¿Para qué estudias?",
    "Anything you're curious about. Friendly cards in plain words, with everyday examples.":
        "Cualquier cosa que te dé curiosidad. Tarjetas sencillas, con ejemplos cotidianos.",
    "Classes and exams. Precise cards grouped by course, with exam-style questions.":
        "Clases y exámenes. Tarjetas precisas agrupadas por asignatura, con preguntas tipo examen.",
    "You can change both later in Settings.": "Puedes cambiar ambas cosas luego en Ajustes.",
    "Hold Space": "Mantén Espacio", "Back": "Atrás",
    "Everywhere": "En todas partes", "Cards": "Tarjetas", "Talking": "Hablando", "Mouse and trackpad": "Ratón y trackpad",
    "Go to a tab": "Ir a una pestaña", "Next tab": "Pestaña siguiente", "Talk / stop": "Hablar / parar", "Search cards": "Buscar tarjetas",
    "Undo delete": "Deshacer borrado", "Fold the panel": "Plegar el panel", "Hide Echo": "Ocultar Echo", "This list": "Esta lista",
    "Flip": "Girar", "Another card (Today)": "Otra tarjeta (Hoy)", "Check an answer": "Comprobar una respuesta", "Move between cards": "Moverse entre tarjetas",
    "Delete (undo-able)": "Borrar (se puede deshacer)", "Card size": "Tamaño de tarjetas", "Talk while held": "Habla mientras mantienes",
    "Stop listening": "Dejar de escuchar", "Change tab": "Cambiar de pestaña", "Back / forward": "Atrás / adelante", "Maximize": "Maximizar",
    "Close  ·  Esc": "Cerrar  ·  Esc", "Hold ghost": "Mantener el fantasma", "Swipe ⇆": "Deslizar ⇆", "Pinch": "Pellizcar",
    "Side buttons": "Botones laterales", "Double-click bar": "Doble clic en la barra", "Space": "Espacio",
    "Fold / open the panel": "Plegar / abrir el panel", "Maximize / restore": "Maximizar / restaurar",
}

TABLES = {"pt": PT, "es": ES}

# sentences with something filled in
PT.update({"{n} card": "{n} card", "{n} cards": "{n} cards", "Card saved in {g}": "Card salvo em {g}", "{n} cards saved": "{n} cards salvos",
           "Moved to {g}": "Movido para {g}", "Deleted “{t}”": "Apagado: “{t}”", "Cards about “{q}”": "Cards sobre “{q}”",
           "Sorted into {n} topics": "Organizados em {n} assuntos", "I couldn't find a card about “{q}”.": "Não achei um card sobre “{q}”.",
           "Back to AI topic ({g})": "Voltar ao assunto da IA ({g})", "Made on {d}": "Feito em {d}"})
ES.update({"{n} card": "{n} tarjeta", "{n} cards": "{n} tarjetas", "Card saved in {g}": "Tarjeta guardada en {g}", "{n} cards saved": "{n} tarjetas guardadas",
           "Moved to {g}": "Movida a {g}", "Deleted “{t}”": "Borrada: “{t}”", "Cards about “{q}”": "Tarjetas sobre “{q}”",
           "Sorted into {n} topics": "Ordenadas en {n} temas", "I couldn't find a card about “{q}”.": "No encontré una tarjeta sobre “{q}”.",
           "Back to AI topic ({g})": "Volver al tema de la IA ({g})", "Made on {d}": "Hecha el {d}"})

PT.update({"Built-in AI  ·  {m}, works offline": "IA embutida  ·  {m}, funciona offline", "Works on Windows, macOS and Linux.": "Funciona no Windows, macOS e Linux.",
           "Echo adds itself to your startup apps.": "O Echo se adiciona aos apps de inicialização.", "Echo adds a login item for you.": "O Echo adiciona um item de início de sessão.",
           "Echo adds itself to ~/.config/autostart.": "O Echo se adiciona em ~/.config/autostart."})
ES.update({"Built-in AI  ·  {m}, works offline": "IA integrada  ·  {m}, funciona sin conexión", "Works on Windows, macOS and Linux.": "Funciona en Windows, macOS y Linux.",
           "Echo adds itself to your startup apps.": "Echo se añade a las apps de inicio.", "Echo adds a login item for you.": "Echo añade un elemento de inicio de sesión.",
           "Echo adds itself to ~/.config/autostart.": "Echo se añade a ~/.config/autostart."})

PT.update({"Automatic  ·  the best AI on this computer": "Automático  ·  a melhor IA deste computador", "Get {n}": "Baixar {n}", "Not running": "Não está aberto",
           "Cards are made by: {e}": "Os cards são feitos por: {e}",
           "Automatic uses Ollama or LM Studio when one is running on this computer (Windows, macOS or Linux), and the built-in AI otherwise. If an AI doesn't answer, the next one steps in.":
           "O automático usa o Ollama ou o LM Studio quando um deles está aberto neste computador (Windows, macOS ou Linux), e a IA embutida nos outros casos. Se uma IA não responder, a próxima assume.",
           "Sort": "Ordenar", "Newest first": "Mais novos primeiro", "Oldest first": "Mais antigos primeiro", "A to Z": "De A a Z", "Least reviewed": "Menos revisados",
           "Fold all": "Recolher tudo", "Open all": "Abrir tudo", "Good morning": "Bom dia", "Good afternoon": "Boa tarde", "Good evening": "Boa noite",
           "Made by {e}": "Feito por {e}", "Click him for a boo!": "Clique nele para um bu!"})
ES.update({"Automatic  ·  the best AI on this computer": "Automático  ·  la mejor IA de este ordenador", "Get {n}": "Descargar {n}", "Not running": "No está abierto",
           "Cards are made by: {e}": "Las tarjetas las hace: {e}",
           "Automatic uses Ollama or LM Studio when one is running on this computer (Windows, macOS or Linux), and the built-in AI otherwise. If an AI doesn't answer, the next one steps in.":
           "El automático usa Ollama o LM Studio cuando uno está abierto en este ordenador (Windows, macOS o Linux), y la IA integrada en otro caso. Si una IA no responde, entra la siguiente.",
           "Sort": "Ordenar", "Newest first": "Más nuevas primero", "Oldest first": "Más antiguas primero", "A to Z": "De la A a la Z", "Least reviewed": "Menos repasadas",
           "Fold all": "Plegar todo", "Open all": "Abrir todo", "Good morning": "Buenos días", "Good afternoon": "Buenas tardes", "Good evening": "Buenas noches",
           "Made by {e}": "Hecha por {e}", "Click him for a boo!": "¡Haz clic en él para un bu!"})

PT["Click to flip  ·  right-click for more"] = "Clique para virar  ·  botão direito para mais"
ES["Click to flip  ·  right-click for more"] = "Clic para girar  ·  clic derecho para más"

PT.update({"Your AI subscription": "Sua assinatura de IA", "{n}  ·  your subscription": "{n}  ·  sua assinatura", "your subscription": "sua assinatura",
  "Use Claude, ChatGPT or Gemini with the plan you already pay for. Click Connect: if the app is on this computer and signed in, that's it. If not, Echo opens the sign-in for you, or you can paste an API key.":
  "Use o Claude, o ChatGPT ou o Gemini com o plano que você já paga. Clique em Conectar: se o app está neste computador e com login feito, pronto. Se não, o Echo abre o login para você, ou você pode colar uma chave de API.",
  "Connect": "Conectar", "Disconnect": "Desconectar", "Connecting…": "Conectando…", "Not connected": "Não conectado", "Connected · your subscription": "Conectado · sua assinatura",
  "Connected · API key, {m}": "Conectado · chave de API, {m}", "Checking {a} on this computer…": "Procurando o {a} neste computador…", "Checking the key…": "Verificando a chave…",
  "That key didn't work. Check it and try again.": "Essa chave não funcionou. Confira e tente de novo.", "Connected to {n}": "Conectado ao {n}",
  "{a} isn't on this computer. Paste an API key, or get the app and click Connect again.": "O {a} não está neste computador. Cole uma chave de API, ou instale o app e clique em Conectar de novo.",
  "Sign in with your {n} account in the window that opened, then click Connect again.": "Entre com sua conta do {n} na janela que abriu e depois clique em Conectar de novo.",
  "Sign in by running “{c}” in a terminal, then click Connect again.": "Faça login rodando “{c}” num terminal e depois clique em Conectar de novo.",
  "Or paste an API key": "Ou cole uma chave de API", "Use key": "Usar chave", "Get a key": "Pegar uma chave", "Get the app": "Baixar o app"})
ES.update({"Your AI subscription": "Tu suscripción de IA", "{n}  ·  your subscription": "{n}  ·  tu suscripción", "your subscription": "tu suscripción",
  "Use Claude, ChatGPT or Gemini with the plan you already pay for. Click Connect: if the app is on this computer and signed in, that's it. If not, Echo opens the sign-in for you, or you can paste an API key.":
  "Usa Claude, ChatGPT o Gemini con el plan que ya pagas. Haz clic en Conectar: si la app está en este ordenador y con la sesión iniciada, listo. Si no, Echo abre el inicio de sesión, o puedes pegar una clave de API.",
  "Connect": "Conectar", "Disconnect": "Desconectar", "Connecting…": "Conectando…", "Not connected": "No conectado", "Connected · your subscription": "Conectado · tu suscripción",
  "Connected · API key, {m}": "Conectado · clave de API, {m}", "Checking {a} on this computer…": "Buscando {a} en este ordenador…", "Checking the key…": "Comprobando la clave…",
  "That key didn't work. Check it and try again.": "Esa clave no funcionó. Revísala e inténtalo de nuevo.", "Connected to {n}": "Conectado a {n}",
  "{a} isn't on this computer. Paste an API key, or get the app and click Connect again.": "{a} no está en este ordenador. Pega una clave de API, o instala la app y haz clic en Conectar otra vez.",
  "Sign in with your {n} account in the window that opened, then click Connect again.": "Inicia sesión con tu cuenta de {n} en la ventana que se abrió y luego haz clic en Conectar otra vez.",
  "Sign in by running “{c}” in a terminal, then click Connect again.": "Inicia sesión ejecutando “{c}” en una terminal y luego haz clic en Conectar otra vez.",
  "Or paste an API key": "O pega una clave de API", "Use key": "Usar clave", "Get a key": "Conseguir una clave", "Get the app": "Conseguir la app"})

PT.update({"All cards": "Todos os cards", "←  Decks": "←  Baralhos", "Pick a deck to see its cards": "Escolha um baralho para ver os cards"})
ES.update({"All cards": "Todas las tarjetas", "←  Decks": "←  Mazos", "Pick a deck to see its cards": "Elige un mazo para ver sus tarjetas"})

# 2.3: the review loop (Not yet / I knew it), how it works, answers you can keep, a calmer Settings
PT.update({
    "{n} cards to review": "{n} cards para revisar", "Skip for now  →": "Pular por agora  →", "Did you know it?": "Você sabia?",
    "Not yet": "Ainda não", "I knew it": "Eu sabia", "Comes back tomorrow  ·  1": "Volta amanhã  ·  1",
    "Comes back later and later  ·  2": "Volta cada vez mais tarde  ·  2", "Think first": "Pense primeiro",
    "Say the answer in your head, then flip the card.": "Responda de cabeça, depois vire o card.", "Go deeper": "Para ir além",
    "All done": "Tudo feito", "You've seen every card that's due.": "Você viu todos os cards de hoje.",
    "Each card you know comes back later, so it sticks. Next up: {t}, {w}.": "Cada card que você sabe volta mais tarde, para fixar. O próximo: {t}, {w}.",
    "Make a new card": "Fazer um card novo", "Practice one more": "Praticar mais um",
    "Say something you want to remember. Echo turns it into a flashcard, and brings it back just before you'd forget it.":
        "Fale algo que você quer lembrar. O Echo transforma em flashcard e traz de volta pouco antes de você esquecer.",
    "How it works": "Como funciona", "today": "hoje", "tomorrow": "amanhã", "in {n} days": "em {n} dias",
    "New": "Novo", "Back tomorrow": "Volta amanhã", "Back in {n} days": "Volta em {n} dias",
    "Answer in your head, then click or press Space": "Responda de cabeça, depois clique ou aperte Espaço",
    "Nice. Back in {n} days": "Boa! Volta em {n} dias", "No problem. It comes back tomorrow": "Tudo bem. Ele volta amanhã",
    "Say it": "Fale", "Tell Echo something you learned. Talk, or type.": "Conte ao Echo algo que você aprendeu. Falando ou digitando.",
    "Echo writes the card": "O Echo escreve o card", "A question on the front, the answer on the back.": "Uma pergunta na frente, a resposta atrás.",
    "Remember it": "Lembre", "Answer in your head, flip the card, and tell Echo if you knew it. What you know comes back less often.":
        "Responda de cabeça, vire o card e diga ao Echo se você sabia. O que você sabe volta com menos frequência.",
    "Say what you want to remember, even a few things at once, and Echo writes the flashcards. Ask a question and it answers. Say find, open or delete to work with your cards.":
        "Fale o que você quer lembrar, até várias coisas de uma vez, e o Echo escreve os flashcards. Faça uma pergunta e ele responde. Diga achar, abrir ou apagar para mexer nos seus cards.",
    "Keep as a card": "Guardar como card", "Writing the card…": "Escrevendo o card…", "Couldn't make the card. Try again.": "Não deu para fazer o card. Tente de novo.",
    "I couldn't answer that just now. You can still keep it as a card.": "Não consegui responder agora. Você ainda pode guardar como card.",
    "Echo writes your cards in your language and listens for it. Voice works offline, right on this computer.":
        "O Echo escreve seus cards no seu idioma e escuta nele. A voz funciona offline, aqui neste computador.",
    "Look and feel": "Aparência", "AI": "IA", "Built-in AI  ·  {m}": "IA embutida  ·  {m}",
    "Runs on this computer: private, works offline, nothing to set up.": "Roda neste computador: privada, funciona offline, nada para configurar.",
    "Your pick isn't ready yet, so the built-in AI is making your cards.": "Sua escolha ainda não está pronta, então a IA embutida está fazendo seus cards.",
    "If it doesn't answer, the built-in AI steps in.": "Se ela não responder, a IA embutida assume.",
    "Hide other AIs  ▴": "Ocultar outras IAs  ▴", "Use another AI (optional)  ▾": "Usar outra IA (opcional)  ▾",
    "Echo {v}  ·  saved as you go": "Echo {v}  ·  salvo na hora", "Not yet / I knew it": "Ainda não / Eu sabia", "Skip (Today)": "Pular (Hoje)",
    "Today": "Hoje"})
ES.update({
    "{n} cards to review": "{n} tarjetas para repasar", "Skip for now  →": "Saltar por ahora  →", "Did you know it?": "¿Lo sabías?",
    "Not yet": "Todavía no", "I knew it": "Lo sabía", "Comes back tomorrow  ·  1": "Vuelve mañana  ·  1",
    "Comes back later and later  ·  2": "Vuelve cada vez más tarde  ·  2", "Think first": "Piensa primero",
    "Say the answer in your head, then flip the card.": "Responde mentalmente y luego gira la tarjeta.", "Go deeper": "Para ir más allá",
    "All done": "Todo listo", "You've seen every card that's due.": "Ya viste todas las tarjetas de hoy.",
    "Each card you know comes back later, so it sticks. Next up: {t}, {w}.": "Cada tarjeta que sabes vuelve más tarde, para que se quede. La próxima: {t}, {w}.",
    "Make a new card": "Hacer una tarjeta nueva", "Practice one more": "Practicar una más",
    "Say something you want to remember. Echo turns it into a flashcard, and brings it back just before you'd forget it.":
        "Di algo que quieras recordar. Echo lo convierte en una tarjeta y te la trae justo antes de que la olvides.",
    "How it works": "Cómo funciona", "today": "hoy", "tomorrow": "mañana", "in {n} days": "en {n} días",
    "New": "Nueva", "Back tomorrow": "Vuelve mañana", "Back in {n} days": "Vuelve en {n} días",
    "Answer in your head, then click or press Space": "Responde mentalmente, luego haz clic o pulsa Espacio",
    "Nice. Back in {n} days": "¡Bien! Vuelve en {n} días", "No problem. It comes back tomorrow": "Sin problema. Vuelve mañana",
    "Say it": "Dilo", "Tell Echo something you learned. Talk, or type.": "Cuéntale a Echo algo que aprendiste. Hablando o escribiendo.",
    "Echo writes the card": "Echo escribe la tarjeta", "A question on the front, the answer on the back.": "Una pregunta delante, la respuesta detrás.",
    "Remember it": "Recuérdalo", "Answer in your head, flip the card, and tell Echo if you knew it. What you know comes back less often.":
        "Responde mentalmente, gira la tarjeta y dile a Echo si lo sabías. Lo que sabes vuelve con menos frecuencia.",
    "Say what you want to remember, even a few things at once, and Echo writes the flashcards. Ask a question and it answers. Say find, open or delete to work with your cards.":
        "Di lo que quieras recordar, incluso varias cosas a la vez, y Echo escribe las tarjetas. Haz una pregunta y responde. Di buscar, abrir o borrar para usar tus tarjetas.",
    "Keep as a card": "Guardar como tarjeta", "Writing the card…": "Escribiendo la tarjeta…", "Couldn't make the card. Try again.": "No se pudo hacer la tarjeta. Inténtalo de nuevo.",
    "I couldn't answer that just now. You can still keep it as a card.": "No pude responder ahora. Aun así puedes guardarlo como tarjeta.",
    "Echo writes your cards in your language and listens for it. Voice works offline, right on this computer.":
        "Echo escribe tus tarjetas en tu idioma y lo escucha. La voz funciona sin conexión, en este ordenador.",
    "Look and feel": "Apariencia", "AI": "IA", "Built-in AI  ·  {m}": "IA integrada  ·  {m}",
    "Runs on this computer: private, works offline, nothing to set up.": "Funciona en este ordenador: privada, sin conexión, nada que configurar.",
    "Your pick isn't ready yet, so the built-in AI is making your cards.": "Tu elección aún no está lista, así que la IA integrada hace tus tarjetas.",
    "If it doesn't answer, the built-in AI steps in.": "Si no responde, la IA integrada toma el relevo.",
    "Hide other AIs  ▴": "Ocultar otras IA  ▴", "Use another AI (optional)  ▾": "Usar otra IA (opcional)  ▾",
    "Echo {v}  ·  saved as you go": "Echo {v}  ·  se guarda al momento", "Not yet / I knew it": "Todavía no / Lo sabía", "Skip (Today)": "Saltar (Hoy)",
    "Today": "Hoy"})

# 2.4: the dock, distinct window buttons, decks you can study, answers Echo checks, notes, exams
PT.update({"Close": "Fechar", "Minimize": "Minimizar", "Restore": "Restaurar", "Open the panel": "Abrir o painel",
           "Answer first, then click or press Space to flip": "Responda primeiro, depois clique ou aperte Espaço para virar",
           "Say or type your answer…": "Fale ou digite sua resposta…", "Check": "Conferir", "Checking…": "Conferindo…", "Skip  →": "Pular  →",
           "Say your answer  ·  S": "Fale sua resposta  ·  S", "S or click to stop": "S ou clique para parar",
           "Say your answer out loud or type it, and Echo checks it. Saying it helps it stick.":
               "Fale sua resposta em voz alta ou digite, e o Echo confere. Falar ajuda a fixar.",
           "You got it": "Acertou", "Almost": "Quase", "Not quite": "Ainda não", "Your answer": "Sua resposta", "(nothing)": "(nada)",
           "Heads up": "Atenção", "Writing a few questions to go deeper…": "Escrevendo algumas perguntas para ir mais fundo…",
           "Saved. Echo spotted a mix-up: see “Heads up”": "Salvo. O Echo achou uma confusão: veja “Atenção”",
           "Studying {g}": "Estudando {g}", "{n} cards left": "faltam {n} cards", "Last card": "Último card", "All decks  ↩": "Todos os baralhos  ↩",
           "You've seen every card in {g} that's due.": "Você já viu todos os cards de {g} para hoje.", "Practice": "Praticar",
           "Study  ·  {n} due": "Estudar  ·  {n} para hoje", "Review this deck's cards on Today": "Revisar os cards deste baralho em Hoje",
           "{n} due": "{n} hoje", "{n} due today": "{n} para revisar hoje", "Nothing due today": "Nada para hoje", "{p}% learned": "{p}% aprendido",
           "Exam {w}": "Prova {w}", "{g} exam {w}": "prova de {g} {w}", "Set exam date": "Definir data da prova", "Exam {d}  ·  {w}": "Prova {d}  ·  {w}",
           "Exam date…": "Data da prova…", "When is the {g} exam?": "Quando é a prova de {g}?", "Exam set: {g}, {w}": "Prova marcada: {g}, {w}",
           "Exam date removed": "Data da prova removida", "Remove the date": "Remover a data", "Cancel": "Cancelar", "Save": "Salvar",
           "Rename…": "Renomear…", "New name:": "Novo nome:", "Renamed to {g}": "Renomeado para {g}",
           "What you say appears here. You can also type, paste your notes, or drop a .txt, .md or .pdf file.":
               "O que você fala aparece aqui. Você também pode digitar, colar suas anotações ou soltar um arquivo .txt, .md ou .pdf.",
           "Reading your notes…": "Lendo suas anotações…", "Reading your notes: part {i} of {n}": "Lendo suas anotações: parte {i} de {n}",
           "Notes ready: about {n} cards' worth. Press Send.": "Anotações prontas: dá uns {n} cards. Aperte Enviar.",
           "That file has no text I can read.": "Esse arquivo não tem texto que eu consiga ler.", "Couldn't read that file.": "Não consegui ler esse arquivo.",
           "Reading PDFs needs pypdf. Copy the text in instead.": "Para ler PDFs é preciso o pypdf. Copie o texto para cá.",
           "Stopping…": "Parando…", "{n} cards from your notes": "{n} cards das suas anotações",
           "I couldn't find anything to make cards from in those notes.": "Não achei nada nessas anotações para virar card.",
           "Say your answer (Today)": "Falar sua resposta (Hoje)", "Right-click deck": "Clique direito no baralho",
           "Study, exam date, rename": "Estudar, data da prova, renomear"})
ES.update({"Close": "Cerrar", "Minimize": "Minimizar", "Restore": "Restaurar", "Open the panel": "Abrir el panel",
           "Answer first, then click or press Space to flip": "Responde primero, luego haz clic o pulsa Espacio para girar",
           "Say or type your answer…": "Di o escribe tu respuesta…", "Check": "Comprobar", "Checking…": "Comprobando…", "Skip  →": "Saltar  →",
           "Say your answer  ·  S": "Di tu respuesta  ·  S", "S or click to stop": "S o clic para parar",
           "Say your answer out loud or type it, and Echo checks it. Saying it helps it stick.":
               "Di tu respuesta en voz alta o escríbela, y Echo la comprueba. Decirla ayuda a recordarla.",
           "You got it": "Correcto", "Almost": "Casi", "Not quite": "Todavía no", "Your answer": "Tu respuesta", "(nothing)": "(nada)",
           "Heads up": "Ojo", "Writing a few questions to go deeper…": "Escribiendo algunas preguntas para profundizar…",
           "Saved. Echo spotted a mix-up: see “Heads up”": "Guardada. Echo vio una confusión: mira “Ojo”",
           "Studying {g}": "Estudiando {g}", "{n} cards left": "quedan {n} tarjetas", "Last card": "Última tarjeta", "All decks  ↩": "Todos los mazos  ↩",
           "You've seen every card in {g} that's due.": "Ya viste todas las tarjetas de {g} para hoy.", "Practice": "Practicar",
           "Study  ·  {n} due": "Estudiar  ·  {n} para hoy", "Review this deck's cards on Today": "Repasar las tarjetas de este mazo en Hoy",
           "{n} due": "{n} hoy", "{n} due today": "{n} para repasar hoy", "Nothing due today": "Nada para hoy", "{p}% learned": "{p}% aprendido",
           "Exam {w}": "Examen {w}", "{g} exam {w}": "examen de {g} {w}", "Set exam date": "Fijar fecha del examen", "Exam {d}  ·  {w}": "Examen {d}  ·  {w}",
           "Exam date…": "Fecha del examen…", "When is the {g} exam?": "¿Cuándo es el examen de {g}?", "Exam set: {g}, {w}": "Examen fijado: {g}, {w}",
           "Exam date removed": "Fecha del examen quitada", "Remove the date": "Quitar la fecha", "Cancel": "Cancelar", "Save": "Guardar",
           "Rename…": "Renombrar…", "New name:": "Nombre nuevo:", "Renamed to {g}": "Renombrado a {g}",
           "What you say appears here. You can also type, paste your notes, or drop a .txt, .md or .pdf file.":
               "Lo que dices aparece aquí. También puedes escribir, pegar tus apuntes o soltar un archivo .txt, .md o .pdf.",
           "Reading your notes…": "Leyendo tus apuntes…", "Reading your notes: part {i} of {n}": "Leyendo tus apuntes: parte {i} de {n}",
           "Notes ready: about {n} cards' worth. Press Send.": "Apuntes listos: dan para unas {n} tarjetas. Pulsa Enviar.",
           "That file has no text I can read.": "Ese archivo no tiene texto que pueda leer.", "Couldn't read that file.": "No pude leer ese archivo.",
           "Reading PDFs needs pypdf. Copy the text in instead.": "Para leer PDF hace falta pypdf. Copia el texto aquí.",
           "Stopping…": "Parando…", "{n} cards from your notes": "{n} tarjetas de tus apuntes",
           "I couldn't find anything to make cards from in those notes.": "No encontré nada en esos apuntes para hacer tarjetas.",
           "Say your answer (Today)": "Decir tu respuesta (Hoy)", "Right-click deck": "Clic derecho en un mazo",
           "Study, exam date, rename": "Estudiar, fecha del examen, renombrar"})
