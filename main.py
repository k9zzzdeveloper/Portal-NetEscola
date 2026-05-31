import asyncio
import sys
import shutil
import os
from config import PORTAL_USER, PORTAL_PASS
from browser import BrowserBot


def print_status(msg: str):
    print(f"  [*] {msg}")


def print_success(msg: str):
    print(f"  [✓] {msg}")


def print_error(msg: str):
    print(f"  [✗] {msg}")


def print_bot(msg: str):
    print(f"\n  🤖 {msg}\n")


async def do_activities(bot, pending_hrefs, subject_name):
    """Executa todas as atividades pendentes de uma matéria usando hrefs pré-carregados."""
    total_done = 0

    for i, act in enumerate(pending_hrefs):
        title = act["title"]
        href = act["href"]
        print_status(f"  [{i+1}/{len(pending_hrefs)}] {title}")

        opened = await bot.open_activity_by_href(href)
        if not opened:
            print_error(f"  Não consegui abrir: {title}")
            continue

        # Pula aula MUITO rápido
        for _ in range(10):
            skipped = await bot.skip_video()
            if not skipped:
                break
            await asyncio.sleep(0.15)

        # Loop de questões - não sai até completar
        max_questions = 30
        activity_done = False
        last_question = ""

        for q in range(max_questions):
            # Espera nova questão carregar (diferente da anterior)
            data = None
            for wait in range(10):
                await asyncio.sleep(0.8)
                data = await bot.extract_h5p_answer_from_json()
                if data and data.get("correct_idx", -1) >= 0:
                    current_q = data.get("question", "")
                    if current_q != last_question or q == 0:
                        break
                    data = None
                if wait == 3 and q == 0:
                    await bot.skip_video()

            if not data or data.get("correct_idx", -1) < 0:
                if await bot.is_activity_complete():
                    print_success(f"  {title}: concluída! ({q} itens)")
                    activity_done = True
                    break
                if q == 0:
                    for _ in range(5):
                        await bot.skip_video()
                        await asyncio.sleep(0.2)
                    data = await bot.extract_h5p_answer_from_json()
                    if not data or data.get("correct_idx", -1) < 0:
                        print_error(f"  Sem H5P em: {title}")
                        break
                else:
                    if await bot.is_activity_complete():
                        print_success(f"  {title}: concluída! ({q} itens)")
                        activity_done = True
                    break

            if not data or data.get("correct_idx", -1) < 0:
                break

            idx = data["correct_idx"]
            letra = data["correct_letter"]
            q_preview = data.get("question", "")[:50]
            last_question = data.get("question", "")
            print_success(f"    Q{q+1}: {letra} ({q_preview}...)")

            # Espera iframe H5P
            frame = await bot.wait_for_h5p_iframe(timeout=12)
            if not frame:
                await asyncio.sleep(2)
                frame = await bot.wait_for_h5p_iframe(timeout=8)
                if not frame:
                    print_error(f"    Q{q+1}: Iframe não carregou")
                    break

            # Clica na alternativa correta
            selected = await bot.click_h5p_alternative(frame, idx)
            if not selected:
                await asyncio.sleep(1.5)
                selected = await bot.click_h5p_alternative(frame, idx)
                if not selected:
                    print_error(f"    Q{q+1}: Não consegui clicar em {letra}")
                    break

            # Verificar
            await asyncio.sleep(0.2)
            await bot.click_h5p_check_button(frame)
            await asyncio.sleep(0.3)

            # Avançar ou Concluir
            advanced = await bot.click_advance_button()
            if not advanced:
                concluded = await bot.click_conclude_button()
                if concluded:
                    print_success(f"  {title}: concluída! ({q+1} itens)")
                    activity_done = True
                    total_done += 1
                    break
                await asyncio.sleep(1)
                advanced = await bot.click_advance_button()
                if not advanced:
                    concluded = await bot.click_conclude_button()
                    if concluded:
                        print_success(f"  {title}: concluída! ({q+1} itens)")
                        activity_done = True
                        total_done += 1
                        break
                    if await bot.is_activity_complete():
                        print_success(f"  {title}: concluída! ({q+1} itens)")
                        activity_done = True
                        total_done += 1
                        break

            total_done += 1
            await asyncio.sleep(0.3)

    return total_done


async def run_section(bot, section_name):
    """Executa todas as atividades pendentes de uma seção (Desafio Crescer, Estudos Básicos, etc)."""
    print_status(f"Expandindo '{section_name}' e buscando matérias...")
    subjects = await bot.get_section_subjects(section_name)

    if not subjects:
        print_error(f"Não achei matérias dentro de '{section_name}'.")
        return 0

    print_success(f"Matérias encontradas: {len(subjects)}")
    for i, s in enumerate(subjects):
        print(f"    {i+1}. {s['text']}")

    total = 0

    for subject in subjects:
        print_status(f"\n--- Matéria: {subject['text']} ---")
        try:
            await subject["element"].click(timeout=5000)
            await bot.wait_for_navigation()
        except Exception:
            await bot.click_sidebar_item(subject["text"])

        print_status("Mapeando atividades pendentes...")
        pending = await bot.find_pending_activities()

        if not pending:
            print_status("Nenhuma atividade pendente.")
            continue

        print_status(f"{len(pending)} atividades pendentes! Abrindo direto por link...")
        done = await do_activities(bot, pending, subject["text"])
        total += done

    return total


async def main():
    print("\n" + "=" * 60)
    print("   🤖 BOT DESAFIO CRESCER - Automação Escolar")
    print("   Respostas direto do JSON (sem IA) | Ultra rápido")
    print("=" * 60)

    # Modo teste?
    test_mode = "--teste" in sys.argv or "--test" in sys.argv

    username = PORTAL_USER
    password = PORTAL_PASS

    if not username or not password:
        print_bot("Não achei suas credenciais no .env. Me passa:")
        username = input("  → Usuário/CPF: ").strip()
        password = input("  → Senha: ").strip()

    bot = BrowserBot()

    try:
        await bot.start(headless=False)
        print_success("Navegador aberto!")

        # LOGIN
        print_status("Fazendo login...")
        await bot.login(username, password)
        print_success("Login OK!")

        # DESAFIO CRESCER
        print_status("Clicando no Desafio Crescer...")
        found = await bot.click_desafio_crescer()
        if not found:
            print_error("Não achei 'Desafio Crescer' na página.")
            await bot.close()
            return

        print_success("Dentro do Desafio Crescer!")

        # Espera sidebar carregar
        print_status("Esperando sidebar carregar...")
        for attempt in range(15):
            page_text = await bot.page.inner_text("body")
            if "desafio crescer" in page_text.lower() or "estudos básicos" in page_text.lower():
                break
            await asyncio.sleep(1.5)

        print_success("Sidebar carregada!")

        # Executa Desafio Crescer
        total = await run_section(bot, "Desafio Crescer")
        print("\n" + "=" * 60)
        print_success(f"DESAFIO CRESCER FINALIZADO! {total} questões respondidas.")
        print("=" * 60)

        # Menu: o que fazer agora?
        done_sections = {"Desafio Crescer"}

        while True:
            print_bot("O que fazer agora? Escolha uma seção da sidebar:")

            known_sections = ["Desafio Crescer", "Estudos Básicos", "Letramento Digital",
                              "Pensamento Computacional", "Só Vem"]

            for i, sec in enumerate(known_sections):
                status = "✅ FEITO" if sec in done_sections else ""
                print(f"    {i+1}. {sec} {status}")
            print(f"    0. Sair")

            choice = input("\n  → Número: ").strip()

            if choice == "0":
                print_bot("Fechando bot. Até mais!")
                break

            try:
                idx = int(choice) - 1
                if 0 <= idx < len(known_sections):
                    section = known_sections[idx]
                    done = await run_section(bot, section)
                    done_sections.add(section)
                    print("\n" + "=" * 60)
                    print_success(f"{section.upper()} FINALIZADO! {done} questões respondidas.")
                    print("=" * 60)
                else:
                    print_error("Opção inválida.")
            except ValueError:
                print_error("Digite um número.")

    except KeyboardInterrupt:
        print("\n\n  Bot interrompido.")
    except Exception as e:
        print_error(f"Erro: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await bot.close()
        # Limpa cache temporário
        if os.path.exists("debug_pages"):
            shutil.rmtree("debug_pages", ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
