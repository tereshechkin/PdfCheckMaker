#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF Check Maker - Генератор PDF-чеков из CSV/JSON данных
"""

import os
import sys
import json
import csv
import platform
from pathlib import Path
from typing import List, Dict, Any, Optional

try:
    import pandas as pd
except ImportError:
    pd = None

try:
    from weasyprint import HTML
except ImportError:
    HTML = None


class PdfCheckMaker:
    """Класс для генерации PDF-чеков из данных CSV/JSON"""
    
    def __init__(self, data_dir: str = "data", templates_dir: str = "templates", output_dir: str = "output"):
        self.data_dir = Path(data_dir)
        self.templates_dir = Path(templates_dir)
        self.output_dir = Path(output_dir)
        
        # Создаем директории, если их нет
        self.data_dir.mkdir(exist_ok=True)
        self.templates_dir.mkdir(exist_ok=True)
        self.output_dir.mkdir(exist_ok=True)
        
        # Проверяем наличие необходимых библиотек
        if HTML is None:
            print("ОШИБКА: Не установлена библиотека WeasyPrint")
            print("Установите её командой: pip install weasyprint")
            sys.exit(1)
        
        if pd is None:
            print("ВНИМАНИЕ: pandas не установлен, будет использован стандартный модуль csv")
    
    def get_data_files(self) -> List[Path]:
        """Получает список всех CSV и JSON файлов в директории data"""
        files = []
        if self.data_dir.exists():
            files.extend(self.data_dir.glob("*.csv"))
            files.extend(self.data_dir.glob("*.json"))
        return sorted(files)
    
    def get_template_files(self) -> List[Path]:
        """Получает список всех HTML файлов в директории templates"""
        files = []
        if self.templates_dir.exists():
            files.extend(self.templates_dir.glob("*.html"))
        return sorted(files)
    
    def load_csv_data(self, file_path: Path) -> List[Dict[str, Any]]:
        """Загружает данные из CSV файла"""
        if pd is not None:
            # Используем pandas, если доступен
            df = pd.read_csv(file_path, encoding='utf-8')
            return df.to_dict('records')
        else:
            # Используем стандартный csv
            data = []
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    data.append(row)
            return data
    
    def load_json_data(self, file_path: Path) -> List[Dict[str, Any]]:
        """Загружает данные из JSON файла"""
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        # Если это список, возвращаем как есть
        if isinstance(data, list):
            return data
        # Если это dict, проверяем наличие ключа с данными
        elif isinstance(data, dict):
            # Ищем первый ключ, который содержит список
            for key, value in data.items():
                if isinstance(value, list):
                    return value
            # Если не нашли, возвращаем весь dict как один элемент списка
            return [data]
        return []
    
    def load_data_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """Загружает данные из файла (CSV или JSON)"""
        if file_path.suffix.lower() == '.csv':
            return self.load_csv_data(file_path)
        elif file_path.suffix.lower() == '.json':
            return self.load_json_data(file_path)
        else:
            raise ValueError(f"Неподдерживаемый формат файла: {file_path.suffix}")
    
    def get_invoice_ids(self, data: List[Dict[str, Any]]) -> List[str]:
        """Извлекает список уникальных invoice id из данных"""
        invoice_ids = set()
        
        # Различные варианты названий ключа для invoice id
        possible_keys = ['invoice_id', 'invoice id', 'invoiceId', 'Invoice ID', 
                        'InvoiceID', 'id', 'ID', 'invoice']
        
        for record in data:
            for key in possible_keys:
                if key in record and record[key] is not None:
                    invoice_ids.add(str(record[key]))
                    break
        
        return sorted(list(invoice_ids))
    
    def filter_data_by_invoice_id(self, data: List[Dict[str, Any]], invoice_id: str) -> List[Dict[str, Any]]:
        """Фильтрует данные по invoice id"""
        possible_keys = ['invoice_id', 'invoice id', 'invoiceId', 'Invoice ID', 
                        'InvoiceID', 'id', 'ID', 'invoice']
        
        filtered = []
        for record in data:
            for key in possible_keys:
                if key in record and str(record[key]) == invoice_id:
                    filtered.append(record)
                    break
        
        return filtered
    
    def load_template(self, template_path: Path) -> str:
        """Загружает HTML-шаблон"""
        with open(template_path, 'r', encoding='utf-8') as f:
            return f.read()
    
    def render_template(self, template: str, invoice_data: List[Dict[str, Any]], invoice_id: str) -> str:
        """Подставляет данные в HTML-шаблон"""
        from datetime import datetime
        
        # Создаем строку с товарами
        items_html = ""
        total_amount = 0
        
        for item in invoice_data:
            description = item.get('Description', item.get('description', ''))
            qty = item.get('Q-ty', item.get('q-ty', item.get('Qty', item.get('qty', ''))))
            price = item.get('Price', item.get('price', ''))
            amount = item.get('Amount', item.get('amount', ''))
            
            # Пытаемся вычислить сумму, если не указана
            try:
                if amount:
                    total_amount += float(str(amount).replace(',', '.'))
                elif price and qty:
                    total_amount += float(str(price).replace(',', '.')) * float(str(qty).replace(',', '.'))
            except (ValueError, TypeError):
                pass
            
            items_html += f"""
            <tr>
                <td>{description}</td>
                <td style="text-align: center;">{qty}</td>
                <td style="text-align: right;">{price}</td>
                <td style="text-align: right;">{amount}</td>
            </tr>
            """
        
        # Получаем текущую дату
        current_date = datetime.now().strftime('%d.%m.%Y')
        
        # Подставляем данные в шаблон
        html = template.replace('{{invoice_id}}', str(invoice_id))
        html = html.replace('{{items}}', items_html)
        html = html.replace('{{total_amount}}', f"{total_amount:.2f}")
        html = html.replace('{{date}}', current_date)
        
        return html
    
    def generate_pdf(self, html_content: str, output_path: Path):
        """Генерирует PDF из HTML контента"""
        # WeasyPrint по умолчанию использует DejaVu Sans, который поддерживает кириллицу
        # Дополнительный CSS не требуется, так как стили уже в HTML-шаблоне
        
        # Генерируем PDF
        html_doc = HTML(string=html_content)
        html_doc.write_pdf(output_path)
    
    def open_pdf(self, pdf_path: Path):
        """Открывает PDF файл в системной программе"""
        system = platform.system()
        
        if system == 'Windows':
            os.startfile(str(pdf_path))
        elif system == 'Darwin':  # macOS
            os.system(f'open "{pdf_path}"')
        elif system == 'Linux':
            os.system(f'xdg-open "{pdf_path}"')
        else:
            print(f"Не удалось автоматически открыть PDF на системе {system}")
    
    def display_menu(self, title: str, items: List[Any], item_name: str = "элемент") -> Optional[int]:
        """Отображает меню выбора и возвращает выбранный индекс"""
        if not items:
            print(f"\nНет доступных {item_name}ов!")
            return None
        
        print(f"\n{'='*50}")
        print(f"  {title}")
        print(f"{'='*50}")
        for i, item in enumerate(items, 1):
            print(f"  {i}. {item}")
        print(f"{'='*50}")
        
        while True:
            try:
                choice = input(f"\nВыберите {item_name} (1-{len(items)}): ").strip()
                index = int(choice) - 1
                if 0 <= index < len(items):
                    return index
                else:
                    print(f"Пожалуйста, введите число от 1 до {len(items)}")
            except ValueError:
                print("Пожалуйста, введите корректное число")
            except KeyboardInterrupt:
                print("\n\nОперация отменена пользователем")
                return None
    
    def run(self):
        """Основной цикл программы"""
        print("\n" + "="*60)
        print("  PDF CHECK MAKER - Генератор PDF-чеков")
        print("="*60)
        
        # Получаем списки файлов
        data_files = self.get_data_files()
        template_files = self.get_template_files()
        
        # Проверяем наличие файлов
        if not data_files:
            print("\nОШИБКА: Не найдено файлов данных в директории 'data'")
            print("Поместите CSV или JSON файлы в директорию 'data'")
            return
        
        if not template_files:
            print("\nОШИБКА: Не найдено HTML-шаблонов в директории 'templates'")
            print("Поместите HTML-шаблоны в директорию 'templates'")
            return
        
        # Выбор файла данных
        data_file_index = self.display_menu(
            "Доступные файлы данных:",
            [f.name for f in data_files],
            "файл данных"
        )
        if data_file_index is None:
            return
        
        selected_data_file = data_files[data_file_index]
        
        # Выбор шаблона
        template_index = self.display_menu(
            "Доступные HTML-шаблоны:",
            [f.name for f in template_files],
            "шаблон"
        )
        if template_index is None:
            return
        
        selected_template = template_files[template_index]
        
        # Загружаем данные и шаблон
        print(f"\nЗагрузка данных из {selected_data_file.name}...")
        try:
            data = self.load_data_file(selected_data_file)
            print(f"Загружено {len(data)} записей")
        except Exception as e:
            print(f"ОШИБКА при загрузке данных: {e}")
            return
        
        print(f"Загрузка шаблона {selected_template.name}...")
        try:
            template = self.load_template(selected_template)
        except Exception as e:
            print(f"ОШИБКА при загрузке шаблона: {e}")
            return
        
        # Получаем список invoice id
        invoice_ids = self.get_invoice_ids(data)
        if not invoice_ids:
            print("\nОШИБКА: Не найдено invoice id в данных")
            print("Убедитесь, что в файле данных есть поле 'invoice_id' или аналогичное")
            return
        
        # Выбор invoice id
        invoice_index = self.display_menu(
            "Доступные чеки (invoice id):",
            invoice_ids,
            "чек"
        )
        if invoice_index is None:
            return
        
        selected_invoice_id = invoice_ids[invoice_index]
        
        # Фильтруем данные по invoice id
        invoice_data = self.filter_data_by_invoice_id(data, selected_invoice_id)
        
        if not invoice_data:
            print(f"\nОШИБКА: Не найдено данных для invoice id: {selected_invoice_id}")
            return
        
        print(f"\nНайдено {len(invoice_data)} позиций для чека {selected_invoice_id}")
        
        # Генерируем HTML
        html_content = self.render_template(template, invoice_data, selected_invoice_id)
        
        # Генерируем PDF
        output_filename = f"check_{selected_invoice_id}_{selected_data_file.stem}.pdf"
        output_path = self.output_dir / output_filename
        
        print(f"\nГенерация PDF...")
        try:
            self.generate_pdf(html_content, output_path)
            print(f"✓ PDF успешно создан: {output_path}")
        except Exception as e:
            print(f"ОШИБКА при генерации PDF: {e}")
            return
        
        # Открываем PDF
        print(f"Открытие PDF...")
        try:
            self.open_pdf(output_path)
            print("✓ PDF открыт в системной программе")
        except Exception as e:
            print(f"Не удалось автоматически открыть PDF: {e}")
            print(f"PDF файл сохранен в: {output_path}")


def main():
    """Точка входа в программу"""
    maker = PdfCheckMaker()
    maker.run()


if __name__ == "__main__":
    main()

