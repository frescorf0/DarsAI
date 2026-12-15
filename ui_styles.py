import streamlit as st
import streamlit.components.v1 as components


def inject_styles(lang):
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700&display=swap');

        .stMarkdown, .stMarkdown p, .stMarkdown li, h1, h2, h3, h4,
        .stCaption, .stButton button p, .stChatInput textarea {
            font-family: 'Cairo', sans-serif;
        }

        footer, #MainMenu { visibility: hidden; }

        .block-container { padding-top: 2.2rem !important; max-width: 820px; }

        header[data-testid="stHeader"] {
            background: transparent !important;
            border: 0 !important;
            box-shadow: none !important;
        }
        [data-testid="stDecoration"],
        [data-testid="stAppDeployButton"],
        [data-testid="stDeployButton"],
        [data-testid="stToolbarActions"],
        .stDeployButton {
            display: none !important;
            visibility: hidden !important;
            width: 0 !important;
            height: 0 !important;
            overflow: hidden !important;
            pointer-events: none !important;
        }
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"],
        button[kind="header"] {
            z-index: 100001 !important;
            visibility: visible !important;
            opacity: 1 !important;
        }

        [data-testid="stChatMessageContent"] p,
        [data-testid="stChatMessageContent"] li {
            unicode-bidi: plaintext;
            text-align: start;
            line-height: 1.9;
        }

        [data-testid="stChatMessage"] {
            border-radius: 16px;
            padding: 0.9rem 1rem;
        }

        [data-testid="stChatMessage"] .stButton button {
            padding: 0.2rem 0.7rem !important;
            min-height: 1.9rem !important;
            font-size: 0.8rem !important;
            border-radius: 999px !important;
        }

        .hero { text-align: center; padding: 0.6rem 0 1rem; }
        .hero h1 { font-size: 2.3rem; margin-bottom: 0.2rem; }
        .hero p { color: #A8A59C; margin: 0; }

        .chip {
            display: inline-block;
            background: rgba(255, 255, 255, 0.08);
            color: #ECE9E1;
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: 999px;
            padding: 3px 12px;
            margin: 3px 0 3px 6px;
            font-size: 0.85rem;
        }

        [data-testid="stChatMessage"] [data-testid="stExpander"] {
            border: 1px solid rgba(255, 255, 255, 0.08) !important;
            border-radius: 12px !important;
            background: transparent !important;
            margin-top: 0.4rem;
        }
        [data-testid="stChatMessage"] [data-testid="stExpander"] summary {
            padding: 0.3rem 0.75rem !important;
            font-size: 0.82rem !important;
            color: #A8A59C;
        }
        [data-testid="stChatMessage"] [data-testid="stExpander"] summary:hover {
            color: #ECE9E1;
        }

        .track-chip {
            display: inline-block;
            background: rgba(56, 189, 248, 0.10);
            color: #BAE6FD;
            border: 1px solid rgba(56, 189, 248, 0.25);
            border-radius: 999px;
            padding: 3px 11px;
            margin: 3px 0 3px 6px;
            font-size: 0.8rem;
        }

        .mod-badge {
            display: inline-block;
            background: rgba(217, 119, 87, 0.16);
            color: #F3C28B;
            border: 1px solid rgba(217, 119, 87, 0.35);
            border-radius: 999px;
            padding: 2px 10px;
            margin: 0 0 6px 0;
            font-size: 0.78rem;
        }

        .verify-note-input {
            text-align: center;
            font-size: 0.72rem;
            line-height: 1.5;
            color: rgba(243, 217, 164, 0.78);
            margin: 0 0 0.35rem 0;
            padding: 0.18rem 0.6rem;
            unicode-bidi: plaintext;
        }

        .typing-box {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 8px 14px;
            border-radius: 999px;
            background: rgba(56, 189, 248, 0.12);
            border: 1px solid rgba(56, 189, 248, 0.35);
            margin: 4px 0 6px 0;
        }

        .typing {
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }

        .typing span {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #38BDF8;
            display: inline-block;
            animation: bounce 1.2s infinite ease-in-out;
        }

        .typing span:nth-child(2) { animation-delay: 0.18s; }
        .typing span:nth-child(3) { animation-delay: 0.36s; }

        @keyframes bounce {
            0%, 80%, 100% {
                opacity: 0.25;
                transform: translateY(0) scale(0.85);
            }
            40% {
                opacity: 1;
                transform: translateY(-6px) scale(1.1);
            }
        }

        @keyframes fadeUp {
            from { opacity: 0; transform: translateY(14px); }
            to { opacity: 1; transform: translateY(0); }
        }
        @keyframes popIn {
            from { opacity: 0; transform: scale(0.8); }
            to { opacity: 1; transform: scale(1); }
        }
        @keyframes floaty {
            0%, 100% { transform: translateY(0) rotate(-4deg); }
            50% { transform: translateY(-7px) rotate(4deg); }
        }
        @keyframes shimmer {
            to { background-position: 200% center; }
        }
        @keyframes aurora {
            0%, 100% { transform: translate(0, 0) scale(1); }
            50% { transform: translate(28px, 18px) scale(1.18); }
        }
        @keyframes pulseRing {
            0% { box-shadow: 0 0 0 0 rgba(217, 119, 87, 0.5); }
            70% { box-shadow: 0 0 0 10px rgba(217, 119, 87, 0); }
            100% { box-shadow: 0 0 0 0 rgba(217, 119, 87, 0); }
        }
        @keyframes breathe {
            0%, 100% { opacity: 0.65; }
            50% { opacity: 1; }
        }

        .hero { position: relative; isolation: isolate; }
        .hero::before, .hero::after {
            content: "";
            position: absolute;
            z-index: -1;
            border-radius: 50%;
            filter: blur(55px);
            pointer-events: none;
        }
        .hero::before {
            width: 220px; height: 220px; left: 10%; top: -40px;
            background: rgba(217, 119, 87, 0.30);
            animation: aurora 9s ease-in-out infinite;
        }
        .hero::after {
            width: 200px; height: 200px; right: 10%; top: 0;
            background: rgba(56, 189, 248, 0.22);
            animation: aurora 12s ease-in-out infinite reverse;
        }
        .logo-emoji {
            display: inline-block;
            animation: floaty 3.4s ease-in-out infinite;
        }
        .logo-text, .side-logo {
            background: linear-gradient(90deg, #D97757, #F3C28B, #38BDF8, #D97757);
            background-size: 200% auto;
            -webkit-background-clip: text;
            background-clip: text;
            -webkit-text-fill-color: transparent;
            animation: shimmer 6s linear infinite;
        }
        .side-logo {
            font-size: 2.2rem;
            font-weight: 700;
            letter-spacing: 2px;
            margin-bottom: 0.75rem;
            width: fit-content;
        }

        [data-testid="stChatMessage"] { animation: fadeUp 0.45s ease backwards; }

        .chip {
            animation: popIn 0.35s ease backwards;
            transition: transform 0.15s ease, background 0.15s ease;
        }
        .chip:nth-child(2) { animation-delay: 0.06s; }
        .chip:nth-child(3) { animation-delay: 0.12s; }
        .chip:nth-child(4) { animation-delay: 0.18s; }
        .chip:nth-child(5) { animation-delay: 0.24s; }
        .chip:nth-child(n+6) { animation-delay: 0.30s; }
        .chip:hover {
            transform: translateY(-2px);
            background: rgba(255, 255, 255, 0.15);
        }

        .typing-box { animation: breathe 1.8s ease-in-out infinite; }

        .stButton button {
            transition: transform 0.15s ease, box-shadow 0.15s ease,
                border-color 0.15s ease;
        }
        .stButton button:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 16px rgba(0, 0, 0, 0.28);
        }
        .stButton button:active { transform: translateY(0) scale(0.98); }
        [data-testid="stMain"] .stButton { animation: fadeUp 0.5s ease backwards; }
        .st-key-stop_btn button {
            border-radius: 999px;
            animation: pulseRing 1.6s ease-out infinite;
        }
        [data-testid="stSidebar"] button[kind="primary"],
        [data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {
            box-shadow: 0 0 0 1px rgba(217, 119, 87, 0.55),
                0 4px 14px rgba(217, 119, 87, 0.25);
        }

        [data-testid="stChatInput"] {
            border-radius: 16px;
            transition: box-shadow 0.25s ease;
        }
        [data-testid="stChatInput"]:focus-within {
            box-shadow: 0 0 0 2px rgba(217, 119, 87, 0.55),
                0 8px 28px rgba(217, 119, 87, 0.18);
        }

        @keyframes dropIn {
            from { opacity: 0; transform: translateY(-18px); }
            to { opacity: 1; transform: translateY(0); }
        }
        @keyframes slideFromRight {
            from { opacity: 0; transform: translateX(22px); }
            to { opacity: 1; transform: none; }
        }
        @keyframes slideFromLeft {
            from { opacity: 0; transform: translateX(-22px); }
            to { opacity: 1; transform: none; }
        }
        @keyframes slideIn {
            from { opacity: 0; transform: translateX(-18px); }
            to { opacity: 1; transform: none; }
        }
        @keyframes avatarPop {
            0% { transform: scale(0) rotate(-40deg); }
            70% { transform: scale(1.15) rotate(6deg); }
            100% { transform: scale(1) rotate(0); }
        }
        @keyframes sweep {
            to { left: 140%; }
        }
        @keyframes rise {
            0% { transform: translateY(0) scale(0.6); opacity: 0; }
            15% { opacity: 0.9; }
            100% { transform: translateY(-90px) scale(1.2); opacity: 0; }
        }
        @keyframes growLine {
            to { width: 140px; }
        }
        @keyframes glowPulse {
            0%, 100% { filter: drop-shadow(0 0 4px rgba(217, 119, 87, 0.25)); }
            50% { filter: drop-shadow(0 0 12px rgba(56, 189, 248, 0.45)); }
        }
        @keyframes drift1 {
            0%, 100% { transform: translate(0, 0); }
            50% { transform: translate(-12vw, -10vh); }
        }
        @keyframes drift2 {
            0%, 100% { transform: translate(0, 0); }
            50% { transform: translate(10vw, 8vh); }
        }

        .block-container { position: relative; isolation: isolate; }
        .block-container::before, .block-container::after {
            content: "";
            position: fixed;
            z-index: -1;
            border-radius: 50%;
            filter: blur(80px);
            pointer-events: none;
            will-change: transform;
        }
        .block-container::before {
            width: 340px; height: 340px; right: 6%; bottom: 8%;
            background: rgba(217, 119, 87, 0.10);
            animation: drift1 26s ease-in-out infinite;
        }
        .block-container::after {
            width: 300px; height: 300px; left: 30%; top: 40%;
            background: rgba(56, 189, 248, 0.08);
            animation: drift2 32s ease-in-out infinite;
        }

        .hero {
            animation: dropIn 0.8s cubic-bezier(0.2, 0.8, 0.2, 1) backwards;
            transition:
                opacity 0.4s cubic-bezier(0.22, 1, 0.36, 1),
                transform 0.45s cubic-bezier(0.22, 1, 0.36, 1);
        }
        .hero.is-dimmed {
            opacity: 0.15;
            transform: scale(0.95) translateY(-8px);
            pointer-events: none;
        }

        .hero-mini-badge {
            position: fixed;
            top: 14px;
            right: 18px;
            z-index: 100002;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 0.32rem 0.9rem;
            border-radius: 999px;
            background: rgba(12, 18, 32, 0.72);
            -webkit-backdrop-filter: blur(18px) saturate(165%);
            backdrop-filter: blur(18px) saturate(165%);
            border: 1px solid rgba(255, 255, 255, 0.16);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25);
            font-size: 1rem;
            font-weight: 700;
            line-height: 1.3;
            white-space: nowrap;
            cursor: pointer;
            opacity: 0;
            transform: translate3d(28px, -10px, 0) scale(0.84);
            pointer-events: none;
            transition:
                opacity 0.42s cubic-bezier(0.22, 1, 0.36, 1),
                transform 0.48s cubic-bezier(0.22, 1, 0.36, 1),
                box-shadow 0.25s ease;
            will-change: transform, opacity;
        }
        .hero-mini-badge.is-visible {
            opacity: 1;
            transform: translate3d(0, 0, 0) scale(1);
            pointer-events: auto;
        }
        .hero-mini-badge:hover {
            box-shadow: 0 10px 28px rgba(56, 189, 248, 0.22);
        }
        .hero-mini-badge .mini-text {
            background: linear-gradient(90deg, #D97757, #F3C28B, #38BDF8, #D97757);
            background-size: 200% auto;
            -webkit-background-clip: text;
            background-clip: text;
            -webkit-text-fill-color: transparent;
            animation: shimmer 6s linear infinite;
        }

        @media (max-width: 640px) {
            .hero-mini-badge {
                top: 10px;
                right: 12px;
                padding: 0.26rem 0.75rem;
                font-size: 0.92rem;
            }
        }

        .sparks {
            position: absolute;
            inset: 0;
            z-index: -1;
            overflow: hidden;
            pointer-events: none;
        }
        .sparks i {
            position: absolute;
            bottom: 0;
            width: 5px;
            height: 5px;
            border-radius: 50%;
            background: #F3C28B;
            opacity: 0;
            animation: rise 5s ease-in infinite;
        }
        .sparks i:nth-child(even) { background: #38BDF8; }
        .sparks i:nth-child(1) { left: 12%; animation-delay: 0s; }
        .sparks i:nth-child(2) { left: 28%; animation-delay: 1.2s; width: 4px; height: 4px; }
        .sparks i:nth-child(3) { left: 44%; animation-delay: 2.4s; width: 6px; height: 6px; }
        .sparks i:nth-child(4) { left: 60%; animation-delay: 0.6s; }
        .sparks i:nth-child(5) { left: 76%; animation-delay: 1.8s; width: 4px; height: 4px; }
        .sparks i:nth-child(6) { left: 90%; animation-delay: 3s; }
        .hero-line {
            height: 3px;
            width: 0;
            margin: 12px auto 0;
            border-radius: 3px;
            background: linear-gradient(90deg, #D97757, #F3C28B, #38BDF8, #D97757);
            background-size: 200% auto;
            animation: growLine 1.1s cubic-bezier(0.2, 0.8, 0.2, 1) 0.3s forwards,
                shimmer 5s linear 1.4s infinite;
        }

        .logo-text, .side-logo {
            animation: shimmer 6s linear infinite, glowPulse 3.6s ease-in-out infinite;
        }

        [data-testid="stChatMessage"] {
            transition: box-shadow 0.25s ease;
        }
        [data-testid="stChatMessage"]:hover {
            box-shadow: 0 8px 26px rgba(0, 0, 0, 0.28);
        }
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),
        [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
            animation: slideFromRight 0.5s cubic-bezier(0.2, 0.8, 0.2, 1) backwards;
        }
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]),
        [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) {
            animation: slideFromLeft 0.5s cubic-bezier(0.2, 0.8, 0.2, 1) backwards;
        }
        [data-testid^="stChatMessageAvatar"], [data-testid^="chatAvatarIcon"] {
            animation: avatarPop 0.55s cubic-bezier(0.34, 1.56, 0.64, 1) 0.1s backwards;
        }

        .typing span:nth-child(2) { background: #A78BFA; }
        .typing span:nth-child(3) { background: #D97757; }
        .think-text {
            font-size: 0.85rem;
            background: linear-gradient(90deg, #8A8F98 25%, #FFFFFF 50%, #8A8F98 75%);
            background-size: 200% auto;
            -webkit-background-clip: text;
            background-clip: text;
            -webkit-text-fill-color: transparent;
            animation: shimmer 2s linear infinite;
        }

        .stButton button { position: relative; overflow: hidden; }
        .stButton button::after {
            content: "";
            position: absolute;
            top: 0;
            left: -130%;
            width: 55%;
            height: 100%;
            background: linear-gradient(100deg, transparent,
                rgba(255, 255, 255, 0.18), transparent);
            transform: skewX(-20deg);
            pointer-events: none;
        }
        .stButton button:hover::after { animation: sweep 0.9s ease; }

        [data-testid="stSidebar"] .stButton,
        [data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"] {
            animation: slideIn 0.45s cubic-bezier(0.2, 0.8, 0.2, 1) backwards;
        }

        [data-testid="stChatInputSubmitButton"] { transition: transform 0.2s ease; }
        [data-testid="stChatInputSubmitButton"]:hover {
            transform: scale(1.14) rotate(-10deg);
        }

        @media (prefers-reduced-motion: reduce) {
            .stApp *, .stApp *::before, .stApp *::after {
                animation-duration: 0.001ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.001ms !important;
            }
        }

        .onb-head { text-align: center; direction: rtl; margin: 0.4rem 0 1rem; }
        .onb-head h2 { margin: 0 0 0.3rem; font-size: 1.7rem; }
        .onb-head p { margin: 0; color: #A8A59C; }
        .onb-card {
            direction: rtl;
            text-align: right;
            padding: 1.1rem 1.2rem 0.9rem;
            margin-bottom: 0.6rem;
            border-radius: 18px;
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid rgba(255, 255, 255, 0.12);
            min-height: 170px;
            transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
            animation: fadeUp 0.5s ease backwards;
        }
        .onb-card:hover {
            transform: translateY(-3px);
            border-color: rgba(217, 119, 87, 0.6);
            box-shadow: 0 10px 28px rgba(0, 0, 0, 0.3);
        }
        .onb-card.featured {
            background: linear-gradient(160deg, rgba(217, 119, 87, 0.16), rgba(56, 189, 248, 0.07));
            border-color: rgba(217, 119, 87, 0.45);
        }
        .onb-ico { font-size: 2rem; line-height: 1; margin-bottom: 0.4rem; }
        .onb-title { font-size: 1.1rem; font-weight: 700; }
        .onb-sub { color: #F3C28B; font-size: 0.85rem; margin-bottom: 0.5rem; }
        .onb-li { font-size: 0.88rem; color: #CFCBC2; line-height: 1.9; }
        .onb-li::before { content: "✓ "; color: #5BC59A; }

        .scope-head {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            gap: 12px;
            flex-wrap: wrap;
            direction: rtl;
            margin: 0.2rem 0 0.15rem;
        }
        .scope-title { font-weight: 700; font-size: 0.95rem; }
        .scope-hint { color: #8F8C84; font-size: 0.78rem; }

        [data-testid="stLayoutWrapper"]:has(> .st-key-scope_bar),
        [data-testid="stElementContainer"]:has(> .st-key-scope_bar),
        .st-key-scope_bar {
            position: sticky;
            top: 3.4rem;
            z-index: 60;
        }
        .st-key-scope_bar {
            padding: 6px 10px;
            margin-bottom: 0.5rem;
            border-radius: 16px;
            background: rgba(31, 30, 29, 0.84);
            -webkit-backdrop-filter: blur(14px);
            backdrop-filter: blur(14px);
            border: 1px solid rgba(255, 255, 255, 0.10);
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.25);
        }

        .welcome-card {
            direction: rtl;
            text-align: right;
            margin: 0.4rem 0 1rem;
            padding: 1.2rem 1.3rem;
            border-radius: 20px;
            background: linear-gradient(160deg, rgba(217, 119, 87, 0.12), rgba(56, 189, 248, 0.06));
            border: 1px solid rgba(255, 255, 255, 0.12);
            animation: fadeUp 0.5s ease backwards;
        }
        .w-hello { color: #A8A59C; font-size: 0.9rem; }
        .w-title { font-size: 1.4rem; font-weight: 700; margin: 0.1rem 0 0.15rem; }
        .w-sub { color: #F3C28B; font-size: 0.9rem; }
        .w-chips { margin: 0.6rem 0 0.2rem; }
        .w-steps {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 10px;
            margin-top: 0.9rem;
        }
        .w-step {
            display: flex;
            gap: 10px;
            align-items: flex-start;
            padding: 10px 12px;
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.08);
            animation: popIn 0.4s ease backwards;
        }
        .w-step:nth-child(2) { animation-delay: 0.08s; }
        .w-step:nth-child(3) { animation-delay: 0.16s; }
        .w-num {
            flex: 0 0 auto;
            width: 26px;
            height: 26px;
            border-radius: 50%;
            background: #D97757;
            color: #fff;
            font-weight: 700;
            font-size: 0.85rem;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .w-step b { display: block; font-size: 0.92rem; }
        .w-step span { color: #A8A59C; font-size: 0.8rem; line-height: 1.6; }
        .w-tags { margin-top: 0.8rem; }
        .w-tag {
            display: inline-block;
            margin: 2px 0 2px 6px;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            color: #BAE6FD;
            background: rgba(56, 189, 248, 0.10);
            border: 1px solid rgba(56, 189, 248, 0.25);
        }
        @media (max-width: 640px) {
            .w-steps { grid-template-columns: 1fr; }
        }
        @media (max-width: 768px) {
            .block-container {
                padding: 3.5rem 0.8rem 6rem !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    if lang == "en":
        st.markdown(
            """
            <style>
            .onb-head, .onb-card, .scope-head, .welcome-card { direction: ltr !important; }
            .onb-card, .welcome-card { text-align: left !important; }
            .chip, .track-chip { margin: 3px 6px 3px 0 !important; }
            .w-tag { margin: 2px 6px 2px 0 !important; }
            </style>
            """,
            unsafe_allow_html=True,
        )


def enable_scroll_on_enter():
    components.html(
        """
        <script>
        (function() {
            const doc = window.parent.document;
            if (doc.__darsaiScrollBound) return;
            doc.__darsaiScrollBound = true;

            function scrollToBottom() {
                const main = doc.querySelector('[data-testid="stAppViewContainer"]');
                if (main) main.scrollTop = main.scrollHeight;
                window.parent.scrollTo({
                    top: doc.documentElement.scrollHeight,
                    behavior: "smooth"
                });
            }

            doc.addEventListener("keydown", function(e) {
                if (e.key === "Enter" && !e.shiftKey) {
                    const ta = e.target;
                    if (ta && ta.tagName === "TEXTAREA" && ta.closest('[data-testid="stChatInput"]')) {
                        setTimeout(scrollToBottom, 80);
                        setTimeout(scrollToBottom, 350);
                    }
                }
            }, true);
        })();
        </script>
        """,
        height=0,
    )


def enable_hero_scroll_effect(back_to_top_label):
    components.html(
        """
        <script>
        (function() {
            const parentDoc = window.parent.document;
            if (parentDoc.getElementById("darsai-hero-script")) return;

            function heroEffect() {
                if (window.__darsaiHeroBound) return;
                window.__darsaiHeroBound = true;

                function mainEl() {
                    return document.querySelector('[data-testid="stMain"]')
                        || document.querySelector('[data-testid="stAppViewContainer"]');
                }

                function badge() {
                    let b = document.getElementById("darsai-mini-hero");
                    if (!b) {
                        b = document.createElement("div");
                        b.id = "darsai-mini-hero";
                        b.className = "hero-mini-badge";
                        b.title = "__BACK_TOP__";
                        b.innerHTML = '<span>📚</span><span class="mini-text">DarsAI</span>';
                        b.addEventListener("click", function() {
                            const m = mainEl();
                            if (m && m.scrollTo) m.scrollTo({ top: 0, behavior: "smooth" });
                            const v = document.querySelector('[data-testid="stAppViewContainer"]');
                            if (v && v.scrollTo) v.scrollTo({ top: 0, behavior: "smooth" });
                            window.scrollTo({ top: 0, behavior: "smooth" });
                        });
                        document.body.appendChild(b);
                    }
                    return b;
                }

                function update() {
                    const b = badge();
                    const hero = document.querySelector(".hero");
                    if (!hero) return;
                    const scrolled = hero.getBoundingClientRect().bottom < 36;
                    b.classList.toggle("is-visible", scrolled);
                    hero.classList.toggle("is-dimmed", scrolled);
                }

                let ticking = false;
                function schedule() {
                    if (ticking) return;
                    ticking = true;
                    window.requestAnimationFrame(function() {
                        ticking = false;
                        update();
                    });
                }

                document.addEventListener("scroll", schedule, { capture: true, passive: true });
                window.addEventListener("resize", schedule);
                update();
            }

            const s = parentDoc.createElement("script");
            s.id = "darsai-hero-script";
            s.textContent = "(" + heroEffect.toString() + ")();";
            parentDoc.head.appendChild(s);
        })();
        </script>
        """.replace("__BACK_TOP__", back_to_top_label),
        height=0,
    )


def scroll_to_answer():
    components.html(
        """
        <script>
        (function () {
            try {
                const doc = window.parent.document;
                const win = window.parent;
                const frame = window.frameElement;
                const msg = frame && frame.closest('[data-testid="stChatMessage"]');
                if (!msg) return;
                const OFFSET = 130;

                function scroller() {
                    let p = msg.parentElement;
                    while (p && p !== doc.body && p !== doc.documentElement) {
                        const o = win.getComputedStyle(p).overflowY;
                        if (o === "auto" || o === "scroll") return p;
                        p = p.parentElement;
                    }
                    return null;
                }

                let timer;
                const evs = ["wheel", "touchstart", "keydown", "mousedown"];
                function stop() {
                    clearInterval(timer);
                    evs.forEach(function (e) { doc.removeEventListener(e, stop, true); });
                }
                evs.forEach(function (e) {
                    doc.addEventListener(e, stop, { passive: true, capture: true });
                });

                function go() {
                    const sc = scroller();
                    const r = msg.getBoundingClientRect();
                    if (sc) {
                        const top = r.top - sc.getBoundingClientRect().top + sc.scrollTop - OFFSET;
                        if (Math.abs(sc.scrollTop - top) > 2) sc.scrollTop = top;
                    } else {
                        const top = r.top + win.scrollY - OFFSET;
                        if (Math.abs(win.scrollY - top) > 2) win.scrollTo(0, top);
                    }
                }
                timer = setInterval(go, 120);
                go();
                setTimeout(stop, 90000);
            } catch (e) {}
        })();
        </script>
        """,
        height=0,
    )