# While Statement Compiler

A small compiler for `while` loops, written in plain Python for a compiler design course.

## Phases

1. Lexical analysis, which produces a token table
2. Syntax analysis with a top-down parser, which prints the syntax tree
3. Semantic checks
4. Pseudo-assembly generation

## Run it

You need Python 3 and no extra packages. Write a loop in `code.txt`, then run:

```bash
python compiler1.py
```

Example input:

```c
while (x < 10) {
    printf("value", x);
    x = x + 1;
}
```

The results are printed and saved to text files next to the program.
