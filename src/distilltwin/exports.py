"""Small standards-based CSV/XLSX writer; no spreadsheet execution or formulas."""
import csv,io,json
from zipfile import ZipFile,ZIP_DEFLATED
from xml.sax.saxutils import escape

def export_history(snapshot,format):
    if format=='json':return json.dumps(snapshot,allow_nan=False).encode(),'application/json'
    points=snapshot['history']
    columns=['time_s','distillate_benzene','bottoms_benzene','reboiler_kW','condenser_kW','reflux_flow_kmol_h','feed_flow_kmol_h','feed_benzene_fraction','material_residual','energy_residual']
    header=columns+[f'T_{i}_K' for i in range(1,21)]+[f'M_{i}_kmol' for i in range(1,21)]
    rows=[header]+[[p[k] for k in columns]+p['tray_temperature_K']+p['tray_holdup_kmol'] for p in points]
    metadata=[['Model','Reduced fixed-pressure dynamic MESH'],['Validation','Numerical only; illustrative equipment assumptions'],['History dropped',snapshot['history_dropped']]]+[[k,v] for k,v in snapshot['assumptions'].items()]
    return export_table(rows,metadata,format)

def export_table(rows,metadata,format):
    if format=='csv':
        f=io.StringIO();csv.writer(f).writerows(rows);return f.getvalue().encode(),'text/csv'
    def col(n):
        s=''
        while n:n,r=divmod(n-1,26);s=chr(65+r)+s
        return s
    def sheet(data):
        out=['<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
        for i,row in enumerate(data,1):
            out.append(f'<row r="{i}">')
            for j,v in enumerate(row,1):
                ref=f'{col(j)}{i}'
                out.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>' if isinstance(v,str) else f'<c r="{ref}"><v>{v}</v></c>')
            out.append('</row>')
        return ''.join(out)+ '</sheetData></worksheet>'
    stream=io.BytesIO()
    with ZipFile(stream,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>''')
        z.writestr('_rels/.rels','''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>''')
        z.writestr('xl/workbook.xml','''<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="History" sheetId="1" r:id="rId1"/><sheet name="Assumptions" sheetId="2" r:id="rId2"/></sheets></workbook>''')
        z.writestr('xl/_rels/workbook.xml.rels','''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/></Relationships>''')
        z.writestr('xl/worksheets/sheet1.xml',sheet(rows))
        z.writestr('xl/worksheets/sheet2.xml',sheet(metadata))
    return stream.getvalue(),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
