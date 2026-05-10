import pandas as pd
import matplotlib.pyplot as plt
from fpdf import FPDF
import os
import io
import streamlit as st
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.mime.text import MIMEText
from email import encoders
from datetime import datetime
import json

# Sistema para memorizar credenciales
CRED_FILE = "credenciales.json"

def cargar_credenciales():
    """Lee el archivo local para recordar el correo y contraseña."""
    if os.path.exists(CRED_FILE):
        try:
            with open(CRED_FILE, "r") as f:
                return json.load(f)
        except:
            pass
    return {"emisor": "", "password": ""}

def guardar_credenciales(emisor, password):
    """Guarda las credenciales localmente para futuros usos."""
    try:
        with open(CRED_FILE, "w") as f:
            json.dump({"emisor": emisor, "password": password}, f)
    except:
        pass

# Lógica y PDF
class ReportGenerator:
    def __init__(self, uploaded_file, titulo_reporte, moneda, logo_file=None, fecha_inicio=None, fecha_fin=None):
        self.uploaded_file = uploaded_file
        self.titulo_reporte = titulo_reporte
        self.moneda = moneda 
        self.logo_file = logo_file
        self.fecha_inicio = fecha_inicio
        self.fecha_fin = fecha_fin
        self.df = None
        self.kpis = {}
        self.pdf_path = "Reporte_Final.pdf"

    def procesar_datos(self):
        try:
            if self.uploaded_file.name.endswith('.csv'):
                self.df = pd.read_csv(self.uploaded_file)
            else:
                self.df = pd.read_excel(self.uploaded_file)

            if self.df.empty: return False, "El archivo está vacío."

            self.df.columns = self.df.columns.str.strip().str.title()
            requeridas = ['Fecha', 'Producto', 'Ventas', 'Costo']
            faltantes = [col for col in requeridas if col not in self.df.columns]
            if faltantes:
                return False, f"Faltan columnas obligatorias: {', '.join(faltantes)}."

            self.df['Ventas'] = pd.to_numeric(self.df['Ventas'], errors='coerce').fillna(0)
            self.df['Costo'] = pd.to_numeric(self.df['Costo'], errors='coerce').fillna(0)
            self.df['Fecha'] = pd.to_datetime(self.df['Fecha'], errors='coerce')
            self.df = self.df.dropna(subset=['Fecha']) 

            # Filtrado por fechas
            if self.fecha_inicio and self.fecha_fin:
                inicio = pd.to_datetime(self.fecha_inicio)
                fin = pd.to_datetime(self.fecha_fin)
                self.df = self.df[(self.df['Fecha'] >= inicio) & (self.df['Fecha'] <= fin)]
                
                if self.df.empty:
                    return False, "No hay ventas en el rango de fechas seleccionado."

            self.df['Ganancia'] = self.df['Ventas'] - self.df['Costo']
            
            # Cálculo de KPIS básicos
            self.kpis['ventas_totales'] = self.df['Ventas'].sum()
            self.kpis['ganancia_neta'] = self.df['Ganancia'].sum()
            self.kpis['margen'] = (self.kpis['ganancia_neta'] / self.kpis['ventas_totales']) * 100 if self.kpis['ventas_totales'] > 0 else 0
            
            if not self.df.empty:
                top_prod_series = self.df.groupby('Producto')['Ventas'].sum()
                self.kpis['top_producto'] = top_prod_series.idxmax()
                self.kpis['top_producto_ventas'] = top_prod_series.max()
            else:
                self.kpis['top_producto'] = "N/A"
                self.kpis['top_producto_ventas'] = 0

            # Insights automáticos
            insights = []
            if not self.df.empty:
                mejor_dia = self.df.groupby('Fecha')['Ventas'].sum().idxmax().strftime('%d/%m/%Y')
                mejor_dia_vta = self.df.groupby('Fecha')['Ventas'].sum().max()
                insights.append(f"El pico maximo de ventas fue el {mejor_dia} con {self.moneda}{mejor_dia_vta:,.2f}.")
                
                # Verificamos si estamos en números rojos
                if self.kpis['ganancia_neta'] < 0:
                    perdida = abs(self.kpis['ganancia_neta'])
                    insights.append(f"ALERTA CRÍTICA: El periodo operó con perdidas netas de {self.moneda}{perdida:,.2f}.")
                    insights.append("Se requiere revisión urgente de la estructura de costos.")
                else:
                    if self.kpis['ventas_totales'] > 0:
                        pct_top = (self.kpis['top_producto_ventas'] / self.kpis['ventas_totales']) * 100
                        insights.append(f"El producto '{self.kpis['top_producto']}' generó el {pct_top:.1f}% de los ingresos.")
                    
                    evaluacion = "Excelente" if self.kpis['margen'] >= 30 else ("Aceptable" if self.kpis['margen'] >= 15 else "Bajo")
                    insights.append(f"El margen de rentabilidad global se mantiene {evaluacion} ({self.kpis['margen']:.1f}%).")
            
            self.kpis['insights'] = insights

            return True, "Datos procesados con éxito."
        except Exception as e:
            return False, f"Error al procesar archivo: {str(e)}"

    def generar_pdf(self):
        try:
            # Generación de gráficas
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

            top_5 = self.df.groupby('Producto')['Ventas'].sum().nlargest(5)
            top_5.plot(kind='bar', ax=ax1, color='#2E86C1', edgecolor='black')
            ax1.set_title('Top 5 Productos por Ingreso', fontweight='bold')
            ax1.set_ylabel(f'Ingresos ({self.moneda})')
            ax1.tick_params(axis='x', rotation=45)

            tendencia = self.df.groupby('Fecha')['Ventas'].sum()
            tendencia.plot(kind='line', ax=ax2, color='#28B463', marker='o', linewidth=2)
            ax2.set_title('Tendencia de Ventas en el Tiempo', fontweight='bold')
            ax2.set_ylabel(f'Ingresos ({self.moneda})')
            ax2.grid(True, linestyle='--', alpha=0.6)

            plt.tight_layout()
            plt.savefig('dashboard.png', dpi=300)
            plt.close()

            # Construcción del PDF
            pdf = FPDF()
            pdf.add_page()
            
            if self.logo_file is not None:
                with open("temp_logo.png", "wb") as f:
                    f.write(self.logo_file.getbuffer())
                pdf.image("temp_logo.png", x=10, y=10, h=20) 
                os.remove("temp_logo.png")
            
            # Título 
            pdf.set_y(15) 
            pdf.set_font('Arial', 'B', 18)
            pdf.set_text_color(46, 134, 193)
            
            titulo = self.titulo_reporte.upper() if self.titulo_reporte else "REPORTE EJECUTIVO DE VENTAS"
            pdf.cell(0, 10, titulo, ln=False, align='C') 
            
            # Fechas 
            if self.fecha_inicio and self.fecha_fin:
                pdf.set_y(23) 
                pdf.set_font('Arial', 'I', 11)
                pdf.set_text_color(100, 100, 100)
                rango_texto = f"Periodo: {self.fecha_inicio.strftime('%d/%m/%Y')} al {self.fecha_fin.strftime('%d/%m/%Y')}"
                pdf.cell(0, 10, rango_texto, ln=False, align='C')

            # Línea divisoria (estético)
            current_y = pdf.get_y() + 12 
            if self.logo_file is not None and current_y < 35:
                current_y = 35

            pdf.line(10, current_y, 200, current_y)
            pdf.set_y(current_y + 10) 

            # Resto del PDF
            pdf.set_text_color(0, 0, 0)
            pdf.set_font('Arial', 'B', 14)
            pdf.cell(0, 10, '1. Resumen de Metricas Clave', ln=True)
            
            pdf.set_font('Arial', '', 12)
            pdf.cell(0, 8, f"- Ingresos Brutos Totales: {self.moneda}{self.kpis['ventas_totales']:,.2f}", ln=True)
            
            # Formato condicional para pérdida o ganancia en el PDF
            if self.kpis['ganancia_neta'] < 0:
                pdf.set_text_color(200, 0, 0) # Rojo para pérdidas
                pdf.cell(0, 8, f"- Ganancia Neta: -{self.moneda}{abs(self.kpis['ganancia_neta']):,.2f} (PÉRDIDA)", ln=True)
                pdf.set_text_color(0, 0, 0) # Regresamos a negro
            else:
                pdf.cell(0, 8, f"- Ganancia Neta: {self.moneda}{self.kpis['ganancia_neta']:,.2f}", ln=True)

            pdf.cell(0, 8, f"- Margen de Rentabilidad: {self.kpis['margen']:.1f}%", ln=True)
            pdf.cell(0, 8, f"- Producto Estrella: {self.kpis['top_producto']}", ln=True)
            pdf.ln(8)

            pdf.set_font('Arial', 'B', 14)
            pdf.cell(0, 10, '2. Análisis y Conclusiones', ln=True)
            pdf.set_font('Arial', '', 12)
            for insight in self.kpis['insights']:
                pdf.cell(0, 8, f"> {insight}", ln=True)
            pdf.ln(8)

            pdf.set_font('Arial', 'B', 14)
            pdf.cell(0, 10, '3. Dashboard Visual', ln=True)
            pdf.image('dashboard.png', x=5, w=200)
            
            pdf.output(self.pdf_path)
            
            if os.path.exists('dashboard.png'):
                os.remove('dashboard.png')
                
            return True, self.pdf_path
        except Exception as e:
            return False, f"Error creando el PDF: {str(e)}"

    def generar_excel_resumido(self):
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            resumen_df = pd.DataFrame([{
                f"Ventas Totales ({self.moneda})": self.kpis['ventas_totales'],
                f"Ganancia Neta ({self.moneda})": self.kpis['ganancia_neta'],
                "Margen (%)": self.kpis['margen'],
                "Producto Estrella": self.kpis['top_producto']
            }])
            resumen_df.to_excel(writer, sheet_name='KPIs Globales', index=False)

            prod_df = self.df.groupby('Producto')['Ventas'].sum().reset_index().sort_values(by='Ventas', ascending=False)
            prod_df.to_excel(writer, sheet_name='Desglose por Producto', index=False)
            
            tendencia_df = self.df.groupby(self.df['Fecha'].dt.date)['Ventas'].sum().reset_index()
            tendencia_df.to_excel(writer, sheet_name='Tendencia Diaria', index=False)
            
        return output.getvalue()

# Función para enviar por gmail
def enviar_correo(destinatarios_str, archivo_pdf, emisor, password, asunto, cuerpo):
    try:
        lista_destinatarios = [email.strip() for email in destinatarios_str.split(',') if email.strip()]
        
        if len(lista_destinatarios) > 50:
            return False, "Límite de seguridad: Envía a un máximo de 50 personas a la vez."
        
        if not lista_destinatarios:
            return False, "No se encontraron correos válidos."

        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(emisor, password)
        
        correos_enviados = 0
        for dest in lista_destinatarios:
            msg = MIMEMultipart()
            msg['From'] = emisor
            msg['To'] = dest
            msg['Subject'] = asunto
            msg.attach(MIMEText(cuerpo, 'plain'))

            with open(archivo_pdf, "rb") as attachment:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment.read())
            encoders.encode_base64(part)
            part.add_header('Content-Disposition', f"attachment; filename= {os.path.basename(archivo_pdf)}")
            msg.attach(part)

            server.sendmail(emisor, dest, msg.as_string())
            correos_enviados += 1
            
        server.quit()
        return True, f"¡Éxito! Reporte enviado a {correos_enviados} destinatario(s)."
    except smtplib.SMTPAuthenticationError:
        return False, "Error de autenticación. Revisa que la contraseña de aplicación sea correcta."
    except Exception as e:
        return False, f"Error al enviar correo: {str(e)}"

# Interfaz de usuario (streamlit)
st.set_page_config(page_title="Sistema de Reportes", page_icon="📈", layout="centered")

if 'pdf_generado' not in st.session_state:
    st.session_state['pdf_generado'] = False
if 'ruta_pdf' not in st.session_state:
    st.session_state['ruta_pdf'] = None
if 'excel_buffer' not in st.session_state:
    st.session_state['excel_buffer'] = None
if 'dashboard_kpis' not in st.session_state:
    st.session_state['dashboard_kpis'] = {}

creds_guardadas = cargar_credenciales()

st.title("Sistema de Reportes Automatizado")
st.markdown("---")

# 1. Zona de carga
st.subheader("1. Carga y Configuración")
col_a, col_b = st.columns(2)
with col_a:
    archivo_subido = st.file_uploader("Sube tu archivo (Excel o CSV)", type=['xlsx', 'csv'])
with col_b:
    logo_subido = st.file_uploader("Sube tu Logo (Opcional)", type=['png', 'jpg', 'jpeg'])

col_tit, col_mon = st.columns([3, 1])
with col_tit:
    titulo_personalizado = st.text_input("Título del PDF:", value="", placeholder="Ej: Reporte Ejecutivo de Ventas")
with col_mon:
    # Selector de moneda con FPDF
    moneda_sel = st.selectbox("Moneda:", ["$", "USD", "EUR", "MXN", "COP", "PEN", "CLP"])

fechas = []

if archivo_subido:
    try:
        if archivo_subido.name.endswith('.csv'):
            df_temp = pd.read_csv(archivo_subido)
        else:
            df_temp = pd.read_excel(archivo_subido)
            
        col_fecha_temp = df_temp.columns[df_temp.columns.str.strip().str.lower() == 'fecha']
        
        if len(col_fecha_temp) > 0:
            df_temp['Fecha_Limpia'] = pd.to_datetime(df_temp[col_fecha_temp[0]], errors='coerce')
            min_date = df_temp['Fecha_Limpia'].dropna().min().date()
            max_date = df_temp['Fecha_Limpia'].dropna().max().date()
            
            st.markdown("**Filtrar Rango del Reporte:**")
            fechas = st.date_input("Selecciona de cuándo a cuándo quieres el reporte:", [min_date, max_date], min_value=min_date, max_value=max_date)
        else:
            st.warning("No se detectó una columna llamada 'Fecha' para el filtro, pero puedes continuar.")
    except Exception as e:
        st.error(f"Error leyendo previsualización: {str(e)}")

    with st.expander("Ver vista previa de los datos subidos", expanded=False):
        st.dataframe(df_temp.head(10), use_container_width=True)

    # 2. Zona de generación y vista previa
    st.subheader("2. Procesamiento Inteligente")
    if st.button("Procesar y Analizar Datos", type="primary", use_container_width=True):
        if len(fechas) == 2 or len(fechas) == 0: 
            with st.spinner("Construyendo tu dashboard analítico..."):
                f_inicio = fechas[0] if len(fechas) == 2 else None
                f_fin = fechas[1] if len(fechas) == 2 else None
                
                app = ReportGenerator(archivo_subido, titulo_personalizado, moneda_sel, logo_subido, f_inicio, f_fin)
                exito_datos, msg_datos = app.procesar_datos()
                
                if exito_datos:
                    exito_pdf, msg_pdf = app.generar_pdf()
                    if exito_pdf:
                        st.session_state['pdf_generado'] = True
                        st.session_state['ruta_pdf'] = msg_pdf
                        st.session_state['excel_buffer'] = app.generar_excel_resumido()
                        st.session_state['dashboard_kpis'] = app.kpis
                        st.session_state['moneda_usada'] = moneda_sel
                    else:
                        st.error(msg_pdf)
                else:
                    st.error(msg_datos)
        else:
            st.error("Por favor selecciona una fecha de inicio y una fecha de fin (ambas) en el calendario.")

# Si ya procesamos los datos, mostramos el dashboard previo en la web
if st.session_state['pdf_generado']:
    st.success("¡Datos procesados exitosamente!")
    
    st.markdown("###Vista Previa de Resultados")
    kpis = st.session_state['dashboard_kpis']
    moneda_act = st.session_state.get('moneda_usada', '$')
    
    col_m1, col_m2, col_m3 = st.columns(3)
    col_m1.metric("Ventas Totales", f"{moneda_act}{kpis['ventas_totales']:,.2f}")
    
    # Manejo visual web para números rojos
    if kpis['ganancia_neta'] < 0:
        col_m2.metric("Ganancia Neta", f"-{moneda_act}{abs(kpis['ganancia_neta']):,.2f}", delta="Pérdida", delta_color="red")
    else:
        col_m2.metric("Ganancia Neta", f"{moneda_act}{kpis['ganancia_neta']:,.2f}")
        
    col_m3.metric("Margen Global", f"{kpis['margen']:.1f}%")
    
    insights_formateados = "\n".join([f"- {i}" for i in kpis.get('insights', [])])
    st.info(f"**Insights Detectados por el Sistema:**\n{insights_formateados}")

    # 3. Zona de distribución
    st.markdown("---")
    st.subheader("3. Exportación y Distribución")
    
    col_dl1, col_dl2 = st.columns(2)
    with col_dl1:
        with open(st.session_state['ruta_pdf'], "rb") as pdf_file:
            st.download_button(
                label="Descargar Reporte Ejecutivo (PDF)",
                data=pdf_file,
                file_name="Reporte_Gerencial.pdf",
                mime="application/pdf",
                use_container_width=True
            )
    with col_dl2:
        st.download_button(
            label="Descargar Resumen Operativo (Excel)",
            data=st.session_state['excel_buffer'],
            file_name="Resumen_Operativo.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )
        
    with st.expander("Enviar PDF por Correo Electrónico", expanded=False):
        st.markdown("**Credenciales de Envío**")
        
        emisor = st.text_input("Tu Correo (Gmail)", value=creds_guardadas.get("emisor", ""))
        password = st.text_input("Contraseña de Aplicación", type="password", value=creds_guardadas.get("password", ""))
        recordar_creds = st.checkbox("Recordar credenciales en este equipo", value=True)
        
        st.markdown("**Destinatarios**")
        destino = st.text_area("Enviar a (correos separados por coma). Máximo 50.", value="")
        
        st.markdown("**Contenido del Mensaje**")
        asunto_correo = st.text_input("Asunto:", value="")
        cuerpo_correo = st.text_area("Mensaje:", value="")
        
        if st.button("Enviar Reporte", use_container_width=True):
            if not (emisor and password and destino and asunto_correo and cuerpo_correo):
                st.warning("Por favor, llena todos los campos para poder enviar el correo.")
            else:
                with st.spinner("Enviando correos de forma segura..."):
                    exito, msg = enviar_correo(
                        destinatarios_str=destino, 
                        archivo_pdf=st.session_state['ruta_pdf'], 
                        emisor=emisor, 
                        password=password,
                        asunto=asunto_correo,
                        cuerpo=cuerpo_correo
                    )
                    if exito:
                        if recordar_creds:
                            guardar_credenciales(emisor, password)
                        st.balloons()
                        st.success(msg)
                    else:
                        st.error(msg)