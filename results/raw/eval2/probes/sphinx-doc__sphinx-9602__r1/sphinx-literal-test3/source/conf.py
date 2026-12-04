extensions = ['sphinx.ext.autodoc']
project = 'lit'
autodoc_typehints = 'signature'
nitpicky = True
master_doc = 'index'
import os, sys
sys.path.insert(0, os.path.abspath('.'))
