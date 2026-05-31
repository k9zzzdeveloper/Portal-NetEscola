"""
Debug script: opens each subject in Desafio Crescer, waits for full load,
and saves the complete rendered HTML for analysis.
"""
import asyncio
import sys
from config import PORTAL_USER, PORTAL_PASS
from browser import BrowserBot


SUBJECTS_TO_CAPTURE = [
    "Ciências",
    "Língua Portuguesa",
    "Matemática",
    "Redação",
]


async def main():
    print("\n=== DEBUG CAPTURE: Salvando HTML de cada matéria ===\n")

    username = PORTAL_USER
    password = PORTAL_PASS

    if not username or not password:
        username = input("Usuário/CPF: ").strip()
        password = input("Senha: ").strip()

    bot = BrowserBot()

    try:
        await bot.start(headless=False)
        print("[*] Navegador aberto")

        # Login
        print("[*] Fazendo login...")
        await bot.login(username, password)
        print("[✓] Login OK")

        # Entra no Desafio Crescer
        print("[*] Abrindo Desafio Crescer...")
        found = await bot.click_desafio_crescer()
        if not found:
            print("[✗] Não encontrou Desafio Crescer!")
            html = await bot.get_page_html()
            with open("debug_capture_error.html", "w", encoding="utf-8") as f:
                f.write(html)
            await bot.close()
            return

        print("[✓] Dentro do Desafio Crescer")

        # Espera sidebar carregar
        print("[*] Esperando sidebar carregar...")
        for attempt in range(20):
            page_text = await bot.page.inner_text("body")
            if "desafio crescer" in page_text.lower() or "estudos básicos" in page_text.lower():
                break
            await asyncio.sleep(2)
        print("[✓] Sidebar carregada")

        # Salva HTML da página inicial (antes de clicar em matéria)
        html = await bot.get_page_html()
        with open("debug_capture_home.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("[✓] HTML da home salvo: debug_capture_home.html")

        # Para cada matéria, clica e salva o HTML completo
        for subject in SUBJECTS_TO_CAPTURE:
            print(f"\n[*] Navegando para: {subject}")

            clicked = await bot.click_sidebar_item(subject)
            if not clicked:
                print(f"[✗] Não conseguiu clicar em '{subject}'")
                continue

            # Espera conteúdo carregar completamente
            print(f"[*] Esperando conteúdo de '{subject}' carregar...")

            # Espera placeloads sumirem (até 20s)
            loaded = False
            for i in range(20):
                await asyncio.sleep(1)
                placeloads = await bot.page.locator('.nui-placeload').count()
                if placeloads == 0:
                    loaded = True
                    break
                if i % 5 == 4:
                    print(f"    Ainda carregando... ({i+1}s, {placeloads} placeloads)")

            if not loaded:
                print(f"[!] Timeout esperando carregar '{subject}' (ainda tem placeloads)")

            # Espera extra para garantir renderização completa
            await asyncio.sleep(2)

            # Salva HTML completo
            html = await bot.get_page_html()
            safe_name = (subject.lower()
                         .replace(" ", "_")
                         .replace("ê", "e")
                         .replace("á", "a")
                         .replace("ã", "a")
                         .replace("ç", "c")
                         .replace("í", "i"))
            filename = f"debug_capture_{safe_name}.html"
            with open(filename, "w", encoding="utf-8") as f:
                f.write(html)

            # Info extra
            url = await bot.get_current_url()
            cards_count = await bot.page.locator('.nui-card').count()
            page_text = await bot.page.inner_text("body")
            has_empty = "não encontramos atividades" in page_text.lower()

            print(f"[✓] Salvo: {filename}")
            print(f"    URL: {url}")
            print(f"    Cards .nui-card: {cards_count}")
            print(f"    Mensagem 'sem atividades': {'SIM' if has_empty else 'NÃO'}")

            # Tenta identificar badges/status nos cards
            try:
                badges = await bot.page.locator('.nui-card svg').count()
                print(f"    SVGs dentro de cards: {badges}")
            except Exception:
                pass

            try:
                badge_imgs = await bot.page.locator('.nui-card img[src*="badge"], .nui-card img[src*="icon"]').count()
                print(f"    Badge imgs: {badge_imgs}")
            except Exception:
                pass

        print("\n=== CAPTURA COMPLETA ===")
        print("Analise os arquivos debug_capture_*.html para identificar:")
        print("  - Diferença entre cards de atividade e banner/carousel")
        print("  - Como identificar status (pendente/em progresso/concluído)")
        print("  - Seletores exatos para cada estado")

        input("\nPressione Enter para fechar o navegador...")

    except KeyboardInterrupt:
        print("\nInterrompido.")
    except Exception as e:
        print(f"[✗] Erro: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await bot.close()


if __name__ == "__main__":
    asyncio.run(main())
