#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_jmx_turbo.py
Uso:
  python patch_jmx_turbo.py VersaoOficial_CartaoVirtual_E2E_Full.jmx VersaoOficial_CartaoVirtual_E2E_TURBO.jmx
O que faz:
- Ultimate Thread Group: deixa 1 linha parametrizada e RÁPIDA (threads, delay, startup, hold, shutdown)
- Constant Throughput Timer: calcula RPM a partir de RPS dentro do JMX (não precisa mais de rpm no .properties)
- CSV Data Set: parametriza filename com ${__P(csv,...)}
- Simple Data Writer: parametriza filename com ${__P(resultsFile,results.jtl)}
- JSR223 Assertion: adiciona “skip” para amostras não-HTTP (evita marcar Transaction Controller como erro)
"""
import sys
from xml.etree import ElementTree as ET

UTG_TAG = 'kg.apc.jmeter.threads.UltimateThreadGroup'
CTT_TAG = 'ConstantThroughputTimer'
CSV_TAG = 'CSVDataSet'
RC_TAG  = 'ResultCollector'
JSR_TAG = 'JSR223Assertion'

# Valores parametrizados sugeridos
UTG_VALS = {
    'num_threads': '${__P(tg_threads,60)}',   # ajuste fácil por -Jtg_threads=...
    'initial_delay': '${__P(tg_delay,0)}',
    'startup': '${__P(tg_start,10)}',
    'hold': '${__P(hold_sec,86400)}',
    'shutdown': '${__P(tg_stop,10)}'
}
# CTT passa a ler RPS e converte para RPM internamente
CTT_EXPR = "${__groovy((props.get('rps') ?: vars.get('rps') ?: '100') as int * 60)}"
CSV_DEFAULT = "C:/Git/Desempenho/Jmeter/usuarios.csv"
RC_FILENAME = "${__P(resultsFile,results.jtl)}"

JSR_SKIP_NON_HTTP_SNIPPET = """
// skip non-HTTP parents (e.g., Transaction Controller)
def code0 = prev.getResponseCode() ?: ""
boolean httpLike = (prev.getURL() != null) || (code0 ==~ /\\d{3}/) || code0.startsWith('Non HTTP')
if (!httpLike) return
""".strip()

def patch_utg(root):
    # No seu JMX o UTG guarda as linhas em collectionProp name='ultimatethreadgroupdata'
    for utg in root.findall(f".//{UTG_TAG}"):
        sched = utg.find("./collectionProp[@name='ultimatethreadgroupdata']")
        if sched is None:
            continue
        for row in sched.findall("./collectionProp"):
            def setp(suffix, value):
                # alguns JMX usam nomes com prefixo; cobrimos os dois
                for name in [f'ultimatethreadgroupdata.{suffix}', suffix]:
                    el = row.find(f"./stringProp[@name='{name}']")
                    if el is not None:
                        el.text = value
                        return True
                return False
            setp('num_threads', UTG_VALS['num_threads'])
            setp('initial_delay', UTG_VALS['initial_delay'])
            setp('startup', UTG_VALS['startup'])
            setp('hold', UTG_VALS['hold'])
            setp('shutdown', UTG_VALS['shutdown'])

def patch_ctt(root):
    for ctt in root.findall(f".//{CTT_TAG}"):
        thr = ctt.find("./doubleProp[@name='ConstantThroughputTimer.throughput']")
        if thr is not None:
            thr.text = CTT_EXPR
        calc = ctt.find("./intProp[@name='ConstantThroughputTimer.calcMode']")
        if calc is not None:
            calc.text = '1'  # All active threads

def patch_csv(root):
    for csv in root.findall(f".//{CSV_TAG}"):
        fn = csv.find("./stringProp[@name='filename']")
        if fn is not None:
            txt = (fn.text or '').strip()
            if not txt.startswith("${__P("):   # só troca se ainda não está parametrizado
                fn.text = f"${{__P(csv,{CSV_DEFAULT})}}"

def patch_rc(root):
    for rc in root.findall(f".//{RC_TAG}"):
        fn = rc.find("./stringProp[@name='filename']")
        if fn is not None and (fn.text or '').strip() != RC_FILENAME:
            fn.text = RC_FILENAME

def patch_jsr(root):
    for jsr in root.findall(f".//{JSR_TAG}"):
        script = jsr.find("./stringProp[@name='script']")
        if script is None:
            continue
        body = script.text or ""
        if "skip non-HTTP parents" in body:
            continue
        script.text = (JSR_SKIP_NON_HTTP_SNIPPET + "\n\n" + body).strip()

def main(infile, outfile):
    tree = ET.parse(infile)
    root = tree.getroot()
    patch_utg(root)
    patch_ctt(root)
    patch_csv(root)
    patch_rc(root)
    patch_jsr(root)
    try:
        ET.indent(tree, space="  ", level=0)  # python 3.9+
    except Exception:
        pass
    tree.write(outfile, encoding="utf-8", xml_declaration=True)

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("uso: python patch_jmx_turbo.py entrada.jmx saida.jmx")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
