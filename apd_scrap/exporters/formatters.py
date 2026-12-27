"""
Formateador de Excel para exportación de datos.

Este módulo proporciona funcionalidades para formatear hojas de Excel
con estilos profesionales, ajustes automáticos y mejoras visuales.
"""

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


class ExcelFormatter:
    """
    Clase para formatear hojas de Excel con estilos profesionales.

    Proporciona métodos para formatear encabezados, ajustar columnas,
    aplicar estilos condicionales y mejorar la apariencia visual.
    """

    def __init__(self):
        """Inicializa el formateador con estilos predefinidos."""
        self._setup_styles()

    def _setup_styles(self):
        """Configura estilos predefinidos para formateo."""
        # Fuente para encabezados
        self.header_font = Font(
            name="Arial",
            size=11,
            bold=True,
            color="FFFFFF",  # Blanco
        )

        # Relleno para encabezados
        self.header_fill = PatternFill(
            start_color="366092",  # Azul oscuro
            end_color="366092",
            fill_type="solid",
        )

        # Alineación general
        self.center_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        # Alineación izquierda
        self.left_alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

        # Alineación derecha (valores en hojas de resumen/metadata)
        self.right_alignment = Alignment(horizontal="right", vertical="center", wrap_text=True)

        # Borde delgado
        self.thin_border = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin"),
        )

        # Borde grueso
        self.thick_border = Border(
            left=Side(style="medium"),
            right=Side(style="medium"),
            top=Side(style="medium"),
            bottom=Side(style="medium"),
        )

    def format_headers(self, sheet, sheet_name: str):
        """
        Formatea los encabezados de una hoja de Excel.

        Args:
            sheet: Hoja de Excel a formatear
            sheet_name: Nombre de la hoja para referencia
        """
        if sheet.max_row < 1:
            return

        # Formatear fila de encabezados
        for cell in sheet[1]:  # Primera fila
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = self.center_alignment
            cell.border = self.thin_border

        # Congelar paneles
        sheet.freeze_panes = "A2"

        # Añadir título de hoja
        if sheet_name:
            sheet.title = sheet_name

    def format_summary_headers(self, sheet):
        """
        Formatea encabezados en la hoja de resumen con estilo especial.

        Args:
            sheet: Hoja de Excel a formatear
        """
        if sheet.max_row < 1:
            return

        # Formatear encabezados principales (fila 1)
        for cell in sheet[1]:
            cell.font = Font(name="Arial", size=14, bold=True, color="366092")
            cell.alignment = self.center_alignment
            cell.border = self.thick_border

        # Formatear encabezados secundarios (fila 3, 5, 7, etc.)
        for row_idx in [3, 5, 7, 9, 11, 13, 15]:  # Filas de categorías
            if row_idx <= sheet.max_row:
                for cell in sheet[row_idx]:
                    cell.font = Font(name="Arial", size=12, bold=True, color="366092")
                    cell.alignment = self.left_alignment
                    cell.border = self.thin_border

    def format_metadata_headers(self, sheet):
        """
        Formatea encabezados en la hoja de metadatos.

        Args:
            sheet: Hoja de Excel a formatear
        """
        if sheet.max_row < 1:
            return

        # Formatear encabezados principales
        for cell in sheet[1]:
            cell.font = Font(name="Arial", size=14, bold=True, color="366092")
            cell.alignment = self.center_alignment
            cell.border = self.thick_border

        # Formatear etiquetas de metadatos
        for row_idx in range(3, sheet.max_row + 1, 2):  # Filas impares
            if row_idx <= sheet.max_row:
                # Primera columna (etiquetas)
                for cell in sheet[row_idx]:
                    cell.font = Font(name="Arial", size=11, bold=True)
                    cell.alignment = self.left_alignment
                    cell.border = self.thin_border

                # Segunda columna (valores)
                if row_idx + 1 <= sheet.max_row:
                    for cell in sheet[row_idx + 1]:
                        cell.alignment = self.left_alignment
                        cell.border = self.thin_border

    def auto_adjust_columns(self, sheet, max_width: int = 50):
        """
        Ajusta automáticamente el ancho de las columnas.

        Args:
            sheet: Hoja de Excel a ajustar
            max_width: Ancho máximo para columnas
        """
        for column in sheet.columns:
            # Calcular ancho basado en contenido
            max_length = 0
            column_letter = get_column_letter(column[0].column)

            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except Exception:
                    pass

            # Aplicar ancho con límite
            adjusted_width = min(max_length + 2, max_width)
            sheet.column_dimensions[column_letter].width = adjusted_width
