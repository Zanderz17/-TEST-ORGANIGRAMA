import streamlit as st
import pandas as pd
import json
import streamlit.components.v1 as components

# Configuración de página
st.set_page_config(layout="wide", page_title="Organigrama Dinámico")
st.title("Organigrama Sky Airline")

# 1. BOTÓN PARA SUBIR EL EXCEL EN LA WEB
uploaded_file = st.file_uploader("Sube tu archivo de dotación (Formato Excel .xlsx)", type=["xlsx"])

if uploaded_file is not None:
    try:
        # 2. Leer el archivo cargado dinámicamente
        df = pd.read_excel(uploaded_file)
        
        # Limpieza de IDs
        df['ID'] = df['Número de Documento'].astype(str).str.strip().str.upper()
        df['ID_Sup'] = df['Número de Documento Supervisor'].astype(str).str.strip().str.upper()
        
        empleados = {}
        
        # 3. Construir diccionario de colaboradores
        for _, row in df.iterrows():
            emp_id = row['ID']
            sup_id = row['ID_Sup']
            
            nombre_partes = [str(row['Nombre']).strip(), str(row['Apellido']).strip()]
            if 'Segundo Apellido' in df.columns and pd.notna(row['Segundo Apellido']):
                nombre_partes.append(str(row['Segundo Apellido']).strip())
                
            nombre_completo = " ".join(nombre_partes).replace('  ', ' ')
            cargo = str(row['Cargo']) if pd.notna(row['Cargo']) else "Sin Cargo"
            
            empleados[emp_id] = {
                "name": nombre_completo, 
                "cargo": cargo,
                "sup_id": sup_id
            }
            
        estructura = {}
        posibles_raices = []
        
        # 4. Mapear jerarquía
        for emp_id, data in empleados.items():
            sup_id = data['sup_id']
            
            if emp_id == sup_id or sup_id == 'NAN' or sup_id == '' or sup_id not in empleados:
                posibles_raices.append(emp_id)
            else:
                if sup_id not in estructura:
                    estructura[sup_id] = []
                estructura[sup_id].append(emp_id)
                
        # 5. Función recursiva para contar reportes directos
        def generar_nodo_json(emp_id):
            info = empleados.get(emp_id, {"name": "Desconocido", "cargo": ""})
            nodo = {"name": info["name"], "cargo": info["cargo"], "team_size": 0}
            
            if emp_id in estructura:
                nodo["team_size"] = len(estructura[emp_id])
                nodo["children"] = [generar_nodo_json(sub_id) for sub_id in estructura[emp_id]]
            else:
                nodo["team_size"] = 0
                
            return nodo

        lista_arbol = [generar_nodo_json(r) for r in posibles_raices]

        if not lista_arbol:
            st.error("No se pudo estructurar el organigrama. Verifica que las columnas coincidan.")
            st.stop()

        # Determinar la cima real basándose en volumen de equipo directo
        verdadera_cima = max(lista_arbol, key=lambda x: x['team_size'])
        json_data_string = json.dumps(verdadera_cima, ensure_ascii=False)

        # 6. MOTOR GRÁFICO D3.JS
        d3_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
        <meta charset="utf-8">
        <style>
          body {{ background-color: #f4f6f9; font-family: 'Segoe UI', sans-serif; margin: 0; overflow: hidden; }}
          .node {{ cursor: pointer; }}
          .node rect {{ fill: #ffffff; stroke: #e0e0e0; stroke-width: 1px; rx: 6px; }}
          .node:hover rect {{ stroke: #2F75B5; stroke-width: 2px; }}
          .node rect {{ filter: drop-shadow(0px 3px 5px rgba(0,0,0,0.06)); }}
          .node text.name {{ font-size: 13px; font-weight: bold; fill: #1a252f; pointer-events: none; }}
          .node text.cargo {{ font-size: 11px; fill: #7f8c8d; pointer-events: none; }}
          .node text.count {{ font-size: 11px; font-weight: bold; fill: #2F75B5; pointer-events: none; }}
          .node rect.count-bg {{ fill: #ebf5ff; rx: 4px; pointer-events: none; }}
          .link {{ fill: none; stroke: #cbd5e1; stroke-width: 1.5px; }}
        </style>
        </head>
        <body>
        <script src="https://d3js.org/d3.v3.min.js"></script>
        <script>
        var treeData = {json_data_string};

        var width = document.documentElement.clientWidth - 40, height = 800;
        var rectW = 230, rectH = 80;

        var zoom = d3.behavior.zoom().scaleExtent([0.2, 2]).on("zoom", function() {{
            svgGroup.attr("transform", "translate(" + d3.event.translate + ")scale(" + d3.event.scale + ")");
        }});

        var svg = d3.select("body").append("svg").attr("width", width).attr("height", height).call(zoom);
        var svgGroup = svg.append("g");

        var initialX = width / 2;
        var initialY = 40;
        zoom.translate([initialX, initialY]);
        svgGroup.attr("transform", "translate(" + initialX + "," + initialY + ")scale(1)");

        var i = 0, duration = 500, root;
        var tree = d3.layout.tree().nodeSize([rectW + 30, rectH + 60]); 

        root = treeData;
        root.x0 = 0; root.y0 = 0;
          
        function colapsar(d) {{
          if (d.children) {{
            d._children = d.children;
            d._children.forEach(colapsar);
            d.children = null;
          }}
        }}
        if (root.children) {{ root.children.forEach(colapsar); }}

        update(root);

        function update(source) {{
          var nodes = tree.nodes(root).reverse(), links = tree.links(nodes);

          nodes.forEach(function(d) {{ d.y = d.depth * (rectH + 50); }});

          var node = svgGroup.selectAll("g.node").data(nodes, function(d) {{ return d.id || (d.id = ++i); }});

          var nodeEnter = node.enter().append("g")
              .attr("class", "node")
              .attr("transform", function(d) {{ return "translate(" + source.x0 + "," + source.y0 + ")"; }})
              .on("click", click);

          nodeEnter.append("rect")
              .attr("width", rectW).attr("height", rectH)
              .attr("x", -(rectW / 2)).attr("y", 0)
              .style("stroke", function(d) {{ return d._children ? "#2F75B5" : "#e0e0e0"; }})
              .style("stroke-width", function(d) {{ return d._children ? "2px" : "1px"; }});

          nodeEnter.append("text").attr("class", "name")
              .attr("x", 0).attr("y", 22).attr("text-anchor", "middle")
              .text(function(d) {{ return d.name && d.name.length > 30 ? d.name.substring(0, 30) + '...' : d.name; }});

          nodeEnter.append("text").attr("class", "cargo")
              .attr("x", 0).attr("y", 40).attr("text-anchor", "middle")
              .text(function(d) {{ return d.cargo && d.cargo.length > 35 ? d.cargo.substring(0, 35) + '...' : d.cargo; }});

          nodeEnter.filter(function(d) {{ return d.team_size > 0; }})
              .append("rect").attr("class", "count-bg")
              .attr("width", 50).attr("height", 20)
              .attr("x", -25).attr("y", 52);

          nodeEnter.filter(function(d) {{ return d.team_size > 0; }})
              .append("text").attr("class", "count")
              .attr("x", 0).attr("y", 66).attr("text-anchor", "middle")
              .text(function(d) {{ return "👥 " + d.team_size; }});

          var nodeUpdate = node.transition().duration(duration)
              .attr("transform", function(d) {{ return "translate(" + d.x + "," + d.y + ")"; }});

          nodeUpdate.select("rect")
              .style("stroke", function(d) {{ return d._children ? "#2F75B5" : "#e0e0e0"; }})
              .style("stroke-width", function(d) {{ return d._children ? "2px" : "1px"; }});

          var nodeExit = node.exit().transition().duration(duration)
              .attr("transform", function(d) {{ return "translate(" + source.x + "," + source.y + ")"; }}).remove();

          var link = svgGroup.selectAll("path.link").data(links, function(d) {{ return d.target.id; }});

          function elbow(d) {{
            var sourceX = d.source.x, sourceY = d.source.y + rectH;
            var targetX = d.target.x, targetY = d.target.y;
            var midY = sourceY + (targetY - sourceY) / 2;
            return "M" + sourceX + "," + sourceY + " V" + midY + " H" + targetX + " V" + targetY;
          }}

          link.enter().insert("path", "g").attr("class", "link")
              .attr("d", function(d) {{ var o = {{x: source.x0, y: source.y0 + rectH}}; return elbow({{source: o, target: o}}); }});

          link.transition().duration(duration).attr("d", elbow);
          link.exit().transition().duration(duration)
              .attr("d", function(d) {{ var o = {{x: source.x, y: source.y}}; return elbow({{source: o, target: o}}); }}).remove();

          nodes.forEach(function(d) {{ d.x0 = d.x; d.y0 = d.y; }});
        }}

        function click(d) {{
          if (d.children) {{ d._children = d.children; d.children = null; }} 
          else {{ d.children = d._children; d._children = null; }}
          update(d);
        }}
        </script>
        </body>
        </html>
        """

        components.html(d3_html, height=820, scrolling=False)

    except Exception as e:
        st.error(f"Error procesando el archivo: {e}")
else:
    st.info("Por favor, sube un archivo Excel para renderizar el organigrama.")