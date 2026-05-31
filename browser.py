import asyncio
import os
import re
import json
from playwright.async_api import async_playwright, Page, Browser
from config import PORTAL_URL


class BrowserBot:
    def __init__(self):
        self.playwright = None
        self.browser: Browser = None
        self.page: Page = None
        self.base_url = ""

    async def start(self, headless=False):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=headless)
        self.page = await self.browser.new_page(viewport={"width": 1366, "height": 768})

    async def login(self, username: str, password: str):
        await self.page.goto(PORTAL_URL, wait_until="domcontentloaded", timeout=60000)
        await self.page.wait_for_selector('input[placeholder="Usuário"]', timeout=30000)

        # Preenche login
        await self.page.locator('input[placeholder="Usuário"]').fill(username)
        await self.page.locator('input[type="password"]').fill(password)

        # Clica em "Logar"
        await self.page.locator('button:has-text("Logar")').click()
        await self.page.wait_for_load_state("domcontentloaded", timeout=30000)
        await asyncio.sleep(1)

        # Fecha modais que aparecem após login (botão X com SVG)
        for _ in range(3):
            try:
                close_btn = self.page.locator('span:has(svg)').first
                await close_btn.click(timeout=2000)
                await asyncio.sleep(0.5)
            except Exception:
                break

    async def wait_for_navigation(self, timeout=60000):
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=timeout)
        except Exception:
            pass

    async def click_desafio_crescer(self):
        """Clica no banner/link do Desafio Crescer (abre nova aba)."""
        selectors = [
            'a:has(img[src*="desafio-crescer"])',
            'a:has(img[alt*="Desafio"])',
            'img[src*="desafio-crescer"]',
            'a:has-text("Desafio Crescer")',
        ]
        for sel in selectors:
            try:
                # Espera nova aba abrir ao clicar
                async with self.page.context.expect_page(timeout=30000) as new_page_info:
                    await self.page.click(sel, timeout=5000)
                new_page = await new_page_info.value
                await new_page.wait_for_load_state("domcontentloaded", timeout=60000)
                self.page = new_page
                return True
            except Exception:
                continue
        return False

    async def expand_sidebar_section(self, section_name: str) -> bool:
        """Expande uma seção da sidebar (Desafio Crescer, Estudos Básicos, etc.)."""
        try:
            section = self.page.locator(f'text="{section_name}"').first
            if not await section.is_visible(timeout=3000):
                return False

            parent = section.locator('..')
            aria = await parent.get_attribute('aria-expanded')
            if aria == 'false':
                await section.click(timeout=3000)
                await asyncio.sleep(0.5)

            if aria is None:
                await section.click(timeout=3000)
                await asyncio.sleep(0.5)
                try:
                    await section.click(timeout=1000)
                    await asyncio.sleep(0.3)
                except Exception:
                    pass

            return True
        except Exception:
            return False

    async def get_section_subjects(self, section_name: str) -> list:
        """Pega as matérias dentro de uma seção expandida da sidebar."""
        # Primeiro expande a seção
        await self.expand_sidebar_section(section_name)
        await asyncio.sleep(0.8)

        subjects = []

        # Tenta XPath pra pegar links filhos da seção
        section_selectors = [
            f'//*[contains(text(),"{section_name}")]/following-sibling::*//a',
            f'//*[contains(text(),"{section_name}")]/parent::*/following-sibling::*//a',
            f'//*[contains(text(),"{section_name}")]/ancestor::li//ul//a',
            f'//*[contains(text(),"{section_name}")]/ancestor::div[1]//ul//a',
        ]

        known_sections = ["desafio crescer", "estudos básicos", "letramento digital",
                          "pensamento computacional", "só vem"]

        for xpath in section_selectors:
            try:
                items = await self.page.locator(f'xpath={xpath}').all()
                if items:
                    for item in items:
                        text = (await item.inner_text()).strip()
                        if not text or len(text) < 3:
                            continue
                        # Ignora se for nome de outra seção
                        if text.lower() in known_sections:
                            continue
                        if text.lower() == section_name.lower():
                            continue
                        subjects.append({"text": text, "element": item})
                    if subjects:
                        return subjects
            except Exception:
                continue

        # Fallback: percorre todos os elementos e pega os que estão ENTRE a seção atual e a próxima
        all_elements = await self.page.locator('a, button, [role="menuitem"], [role="treeitem"], li > a, li > span').all()
        in_section = False

        for el in all_elements:
            try:
                text = (await el.inner_text()).strip()
                if not text or len(text) < 3:
                    continue

                # Encontrou a seção que queremos
                if not in_section:
                    if section_name.lower() == text.lower().strip():
                        in_section = True
                    continue

                # Já estamos dentro da seção - para se encontrar outra seção
                if any(s == text.lower().strip() for s in known_sections):
                    break

                # É uma matéria dentro da seção
                if text.lower() not in known_sections:
                    subjects.append({"text": text, "element": el})
            except Exception:
                continue

        return subjects

    async def get_sidebar_subjects(self) -> list:
        """Pega as matérias expandindo Desafio Crescer na sidebar."""
        await asyncio.sleep(1)
        subjects = await self.get_section_subjects("Desafio Crescer")
        if not subjects:
            subjects = await self.get_section_subjects("Estudos Básicos")
        return subjects

    async def click_sidebar_item(self, text: str) -> bool:
        """Clica em um item da barra lateral pelo texto."""
        try:
            item = self.page.locator(f'a:has-text("{text}")').first
            await item.click(timeout=5000)
            await self.wait_for_navigation()
            return True
        except Exception:
            pass
        try:
            await self.page.click(f'text="{text}"', timeout=5000)
            await self.wait_for_navigation()
            return True
        except Exception:
            return False

    async def wait_for_content_load(self, timeout=15) -> bool:
        """Espera o conteúdo principal carregar (placeholders sumirem)."""
        for _ in range(timeout):
            await asyncio.sleep(1)
            placeloads = await self.page.locator('.nui-placeload').count()
            if placeloads == 0:
                return True
        return False

    async def find_pending_activities(self) -> list:
        """Encontra atividades PENDENTES (não concluídas). Retorna lista de dicts com href e título.
        Salva todos os links de uma vez pra navegar direto sem voltar pra lista."""
        await self.wait_for_content_load(timeout=15)
        await asyncio.sleep(0.5)

        page_text = await self.page.inner_text("body")
        if "não encontramos atividades" in page_text.lower():
            return []

        pending = []
        cards = await self.page.locator('a:has(.nui-card-white)').all()

        for card in cards:
            try:
                tooltip_el = card.locator('[data-nui-tooltip]')
                tooltip = await tooltip_el.get_attribute('data-nui-tooltip', timeout=2000)
                if not tooltip or tooltip.lower() not in ("pendente", "em progresso"):
                    continue
                href = await card.get_attribute('href')
                title_el = card.locator('h4')
                title = await title_el.inner_text(timeout=2000) if await title_el.count() > 0 else "Sem título"
                if href:
                    pending.append({"href": href, "title": title.strip()})
            except Exception:
                continue

        return pending

    async def open_activity_by_href(self, href: str) -> bool:
        """Abre uma atividade direto pelo link salvo, sem precisar voltar pra lista."""
        try:
            if not self.base_url:
                from urllib.parse import urlparse
                parsed = urlparse(self.page.url)
                self.base_url = f"{parsed.scheme}://{parsed.netloc}"
            full_url = href if href.startswith('http') else self.base_url + href
            await self.page.goto(full_url, wait_until="domcontentloaded", timeout=30000)

            # Espera SPA renderizar
            for _ in range(15):
                await asyncio.sleep(0.5)
                try:
                    body_len = await self.page.evaluate("() => document.body.innerText.length")
                    if body_len > 100:
                        return True
                except Exception:
                    pass
            return True
        except Exception:
            return False

    async def skip_video(self) -> bool:
        """Pula a aula/vídeo o mais rápido possível."""
        skip_selectors = [
            'button:has-text("Pular")', 'button:has-text("Avançar")',
            'button:has-text("Próximo")', 'button:has-text("Continuar")',
            'button:has-text("Ir para")', 'button:has-text("Itens")',
            'a:has-text("Pular")', 'a:has-text("Avançar")',
            'a:has-text("Próximo")', 'a:has-text("Continuar")',
            'a:has-text("Itens")',
        ]
        for sel in skip_selectors:
            try:
                btn = self.page.locator(sel).first
                if await btn.is_visible(timeout=300):
                    await btn.click(timeout=800)
                    return True
            except Exception:
                continue
        return False

    async def get_h5p_frame(self):
        """Pega o frame H5P diretamente via page.frames() - mais confiável que frame_locator."""
        for frame in self.page.frames:
            if frame == self.page.main_frame:
                continue
            try:
                url = frame.url
                name = frame.name
                # H5P frames: tem h5p no nome/URL, ou iframe sem src (about:blank/srcdoc/empty)
                is_h5p = ('h5p' in name.lower() or 'h5p' in url.lower() or
                          url in ('', 'about:blank', 'about:srcdoc'))
                if is_h5p:
                    # Confirma que tem conteúdo H5P dentro (não é iframe vazio)
                    try:
                        body = await frame.locator('body').inner_text(timeout=2000)
                        if len(body.strip()) > 10:
                            return frame
                    except Exception:
                        pass
            except Exception:
                continue
        return None

    async def wait_for_h5p_iframe(self, timeout=20):
        """Espera o iframe H5P carregar com alternativas clicáveis. Retorna o frame direto."""
        for _ in range(timeout):
            frame = await self.get_h5p_frame()
            if frame:
                try:
                    # Checa se tem alternativas renderizadas
                    for sel in ['.h5p-answer', '.h5p-alternative-container', 'li.h5p-answer', '.h5p-answers li', 'ul.h5p-answers li', '[role="radio"]', '.h5p-option', 'li']:
                        count = await frame.locator(sel).count()
                        if count >= 2:
                            return frame
                except Exception:
                    pass
            await asyncio.sleep(1)
        return None

    async def dump_h5p_iframe_html(self, filename="debug_iframe.html"):
        """Desativado - não salva mais debug em disco."""
        return None

    async def extract_h5p_answer_from_json(self) -> dict:
        """Extrai a resposta correta do jsonContent do H5P embutido no HTML.
        Pega TODOS os jsonContent e retorna o último que tem 'answers' (questão atual)."""
        try:
            html = await self.page.content()

            # Encontra TODOS os jsonContent no HTML
            all_data = []
            search_str = '"jsonContent":"'
            start_pos = 0

            while True:
                idx = html.find(search_str, start_pos)
                if idx < 0:
                    break

                start = idx + len(search_str)

                # Percorre até achar a " de fechamento (não escapada)
                i = start
                while i < len(html):
                    if html[i] == '\\' and i + 1 < len(html):
                        i += 2
                        continue
                    if html[i] == '"':
                        break
                    i += 1

                raw = html[start:i]
                start_pos = i + 1

                if not raw:
                    continue

                try:
                    decoded = raw.encode('utf-8').decode('unicode_escape')
                    data = json.loads(decoded)
                    if 'answers' in data:
                        all_data.append(data)
                except Exception:
                    continue

            if not all_data:
                return {}

            # Usa o ÚLTIMO jsonContent com answers (é a questão atual na tela)
            data = all_data[-1]

            correct_idx = -1
            alternatives = []
            for i, ans in enumerate(data['answers']):
                text = re.sub(r'<[^>]+>', '', ans.get('text', '')).strip()
                alternatives.append(text)
                if ans.get('correct', False):
                    correct_idx = i

            question = ""
            if 'question' in data:
                question = re.sub(r'<[^>]+>', '', data['question']).strip()
                question = re.sub(r'\s+', ' ', question)

            return {
                "question": question,
                "alternatives": alternatives,
                "correct_idx": correct_idx,
                "correct_letter": chr(65 + correct_idx) if correct_idx >= 0 else ""
            }
        except Exception:
            return {}

    async def click_h5p_alternative(self, frame, idx: int) -> bool:
        """Clica na alternativa dentro do iframe H5P pelo índice. frame = Frame object."""
        selectors = [
            '.h5p-answer',
            '.h5p-answers li',
            'ul.h5p-answers li',
            '.h5p-alternative-container',
            'li.h5p-answer',
            '.h5p-answers .h5p-alternative-container',
            '[role="radio"]',
            '.h5p-option',
        ]
        for sel in selectors:
            try:
                elements = frame.locator(sel)
                count = await elements.count()
                if count > idx:
                    await elements.nth(idx).click(timeout=3000)
                    return True
            except Exception:
                continue

        # Último fallback: qualquer li dentro do body
        try:
            lis = frame.locator('li')
            count = await lis.count()
            if count > idx:
                await lis.nth(idx).click(timeout=3000)
                return True
        except Exception:
            pass

        return False

    async def click_h5p_check_button(self, frame) -> bool:
        """Clica no botão Verificar/Check dentro do iframe H5P."""
        try:
            selectors = [
                '.h5p-question-check-answer',
                '.h5p-joubelui-button',
                'button.h5p-joubelui-button',
                'button:has-text("Verificar")',
                'button:has-text("Check")',
            ]
            for sel in selectors:
                try:
                    btn = frame.locator(sel)
                    count = await btn.count()
                    if count > 0:
                        if await btn.first.is_visible(timeout=1000):
                            await btn.first.click(timeout=3000)
                            return True
                except Exception:
                    continue

            # Fallback: qualquer botão com texto relevante
            buttons = frame.locator('button')
            count = await buttons.count()
            for i in range(count):
                try:
                    b = buttons.nth(i)
                    if await b.is_visible(timeout=500):
                        text = await b.inner_text(timeout=500)
                        if any(w in text.lower() for w in ['verificar', 'check', 'enviar', 'confirmar']):
                            await b.click(timeout=2000)
                            return True
                except Exception:
                    continue
            return False
        except Exception:
            return False

    async def click_advance_button(self) -> bool:
        """Clica no botão de avançar no frame principal (fora do H5P)."""
        advance_selectors = [
            'button:has-text("Avançar")', 'button:has-text("Próxim")',
            'button:has-text("Continuar")', 'button:has-text("Next")',
            'a:has-text("Avançar")', 'a:has-text("Próxim")',
            'a:has-text("Continuar")',
            '[class*="next"]', '[class*="advance"]',
        ]
        for sel in advance_selectors:
            try:
                btn = self.page.locator(sel).first
                if await btn.is_visible(timeout=1000):
                    await btn.click(timeout=2000)
                    return True
            except Exception:
                continue
        return False

    async def click_conclude_button(self) -> bool:
        """Clica no botão 'Concluir Atividade' que aparece após a última questão."""
        conclude_selectors = [
            'button:has-text("Concluir")',
            'a:has-text("Concluir")',
            'button:has-text("Finalizar")',
            'a:has-text("Finalizar")',
            'button:has-text("Concluir Atividade")',
            'a:has-text("Concluir Atividade")',
        ]
        for sel in conclude_selectors:
            try:
                btn = self.page.locator(sel).first
                if await btn.is_visible(timeout=1500):
                    await btn.click(timeout=3000)
                    return True
            except Exception:
                continue
        return False

    async def is_activity_complete(self) -> bool:
        """Verifica se a atividade foi concluída."""
        try:
            result = await self.page.evaluate("""() => {
                const body = document.body.innerText.toLowerCase();
                const hasCompletion = body.includes('parabéns') || body.includes('você concluiu');
                // Se não tem iframe H5P na página, pode ser tela de conclusão
                const hasH5P = document.querySelector('iframe.h5p-iframe, iframe[id*="h5p"]');
                return hasCompletion && !hasH5P;
            }""")
            return result
        except Exception:
            return False

    async def save_debug_html(self, filename: str):
        """Salva HTML da página atual para debug."""
        os.makedirs("debug_pages", exist_ok=True)
        html = await self.page.content()
        filepath = os.path.join("debug_pages", filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html)

    async def get_current_url(self) -> str:
        return self.page.url

    async def get_page_html(self) -> str:
        return await self.page.content()

    async def close(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
