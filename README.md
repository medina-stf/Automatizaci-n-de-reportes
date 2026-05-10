Sistema Inteligente de Reportes Automatizados

Sistema desarrollado en Python y Streamlit para automatizar la generación de reportes empresariales a partir de archivos Excel o CSV.

El sistema procesa datos de ventas, calcula KPIs automáticamente, genera dashboards visuales, crea reportes ejecutivos en PDF y permite distribuirlos por correo electrónico.

#Características

> Procesamiento automático de archivos Excel y CSV
> Generación de KPIs empresariales
> Insights automáticos de negocio
> Dashboard visual con gráficas
> Exportación a PDF ejecutivo
> Exportación de resumen en Excel
> Filtros por rango de fechas
> Personalización con logos empresariales
> Envío masivo por correo electrónico
> Interfaz web interactiva con Streamlit

#Tecnologías utilizadas

> Python
> Pandas
> Matplotlib
> Streamlit
> FPDF
> OpenPyXL
> SMTP (correo electrónico)

#Estructura esperada del archivo

> El sistema espera archivos con las siguientes columnas:

> Fecha |	Producto |	Ventas	|   Costo

#KPIs generados automáticamente

> Ventas totales
> Ganancia neta
> Margen de rentabilidad
> Producto estrella
> Tendencia de ventas
> Insights automáticos

#Envío de correos

El sistema utiliza Gmail SMTP para enviar reportes automáticamente.

Se recomienda usar:

> Contraseña de aplicación de Gmail
> Variables de entorno para producción