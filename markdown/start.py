import markdown

file = '/Users/alexandercarnevale/repos/docU/tooling/tests/glossary_with_attr_list.md'

with open(file, "r", encoding="utf-8") as input_file:
    text = input_file.read()

print("NO EXTENSIONS")
print(text)

# from file
# output not working as expected
#markdown.markdownFromFile(input=file, output='file2')

# Markdown class
#md = markdown.Markdown()
## .reset() as best practice before conversion
#html = md.reset().convert(text)
#print(html)
