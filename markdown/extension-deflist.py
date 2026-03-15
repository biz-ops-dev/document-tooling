import markdown

file = '/Users/alexandercarnevale/repos/docU/tooling/tests/glossary_with_attr_list.md'

with open(file, "r", encoding="utf-8") as input_file:
    text = input_file.read()



# with deflist extension
html = markdown.markdown(text, extensions=['def_list'])
print("DEFLIST EXTENSIONS ONLY")
print(html)

html = markdown.markdown(text, extensions=['def_list',
                                           'attr_list'])
print(html)
print("DEFLIST and ATTR_LIST EXTENSIONS")
print(html)



