project = 'x'
master_doc = 'index'
extensions = []

def dump(app, domain, objtype, contentnode):
    if domain != 'py' or objtype != 'function':
        return
    print('CTX', app.env.ref_context)
    from sphinx import addnodes
    for node in contentnode.traverse(addnodes.pending_xref):
        print('XREF', node.get('reftype'), node.get('reftarget'), node.get('py:module'), node.get('py:class'), node.get('refspecific'))

def setup(app):
    app.connect('object-description-transform', dump)
