KEYWORDS   = ["while", "printf"]
OPERATORS  = ['<', '>', '=', '+', '-', '*', '/', '!']
SEPARATORS = ['(', ')', '{', '}', ';', ':', ',']

lexeme_table = []   # list of (lexeme, token_type)
tokens       = []   # same list, used by the parser
pos          = 0    # current parser position
tree_lines   = []   # syntax tree output lines


# =============================================================================
# PHASE 1 — LEXICAL ANALYZER
# =============================================================================

def lexical_analysis():

    global lexeme_table

    try:
        with open("code.txt", "r", encoding="utf-8") as f:
            source = f.read()
    except FileNotFoundError:
        print("ERROR: code.txt not found.")
        return False

    lexeme_table = []
    i = 0

    while i < len(source):
        ch = source[i]

        # ── Whitespace ────────────────────────────────────────────────────────
        if ch in (' ', '\n', '\t', '\r'):
            i += 1
            continue

        # ── String literal  "..." ─────────────────────────────────────────────
        if ch == '"':
            current = ch
            i += 1
            while i < len(source) and source[i] != '"':
                current += source[i]
                i += 1
            current += '"'
            i += 1
            lexeme_table.append((current, "STRING"))
            continue

        # ── Keyword or Identifier ─────────────────────────────────────────────
        if (ch >= 'a' and ch <= 'z') or (ch >= 'A' and ch <= 'Z'):
            current = ""
            while i < len(source) and (
                (source[i] >= 'a' and source[i] <= 'z') or
                (source[i] >= 'A' and source[i] <= 'Z') or
                (source[i] >= '0' and source[i] <= '9')
            ):
                current += source[i]
                i += 1

            if current in KEYWORDS:
                lexeme_table.append((current, "KEYWORD"))
            else:
                lexeme_table.append((current, "IDENTIFIER"))
            continue

        # ── Number ────────────────────────────────────────────────────────────
        if ch >= '0' and ch <= '9':
            current = ""
            while i < len(source) and (source[i] >= '0' and source[i] <= '9'):
                current += source[i]
                i += 1
            lexeme_table.append((current, "NUMBER"))
            continue

        # ── Increment operator ++  (must be checked before single +) ─────────
        if ch == '+' and i + 1 < len(source) and source[i + 1] == '+':
            lexeme_table.append(("++", "INCREMENT"))
            i += 2
            continue

        # ── Operator  (handles two-char: <=  >=  ==  !=) ─────────────────────
        if ch in OPERATORS:
            lexeme = ch
            i += 1
            if i < len(source) and source[i] == '=':
                lexeme += source[i]
                i += 1
            lexeme_table.append((lexeme, "OPERATOR"))
            continue

        # ── Separator ─────────────────────────────────────────────────────────
        if ch in SEPARATORS:
            lexeme_table.append((ch, "SEPARATOR"))
            i += 1
            continue

        # ── Unknown character ─────────────────────────────────────────────────
        lexeme_table.append((ch, "UNKNOWN"))
        i += 1

    return True


# =============================================================================
# PHASE 2 — SYNTAX ANALYZER  (LL Top-Down, Left-Most Derivation)
# =============================================================================

# ── Helpers ───────────────────────────────────────────────────────────────────

def cur():
    """Return the current token without consuming it."""
    if pos < len(tokens):
        return tokens[pos]
    return ("EOF", "EOF")

def node(label, level):
    """Append a tree line at the given indentation level."""
    tree_lines.append("|   " * level + "|-- " + label)

def match_val(expected, level):
    """Consume the current token if its lexeme equals `expected`."""
    global pos
    if cur()[0] == expected:
        node(f"match '{expected}'", level)
        pos += 1
    else:
        raise SyntaxError(
            f"Expected '{expected}' but got '{cur()[0]}' ({cur()[1]}) at position {pos}"
        )

def match_type(expected_type, level):
    """Consume the current token if its type equals `expected_type`."""
    global pos
    if cur()[1] == expected_type:
        node(f"match {cur()[0]} ({expected_type})", level)
        pos += 1
    else:
        raise SyntaxError(
            f"Expected type {expected_type} but got '{cur()[0]}' ({cur()[1]}) at position {pos}"
        )

# ── Grammar rules ─────────────────────────────────────────────────────────────

def parse_expression(level):
    """
    EXPRESSION -> (IDENTIFIER | NUMBER) (OPERATOR (IDENTIFIER | NUMBER))?
    """
    node("Expression", level)

    if cur()[1] == "IDENTIFIER":
        match_type("IDENTIFIER", level + 1)
    elif cur()[1] == "NUMBER":
        match_type("NUMBER", level + 1)
    else:
        raise SyntaxError(f"Expected IDENTIFIER or NUMBER, got '{cur()[0]}'")

    # Optional binary operator part  e.g.  i + 1
    if pos < len(tokens) and cur()[1] == "OPERATOR":
        op = cur()[0]
        node(f"Operator: {op}", level + 1)
        match_val(op, level + 1)
        if cur()[1] == "IDENTIFIER":
            match_type("IDENTIFIER", level + 1)
        elif cur()[1] == "NUMBER":
            match_type("NUMBER", level + 1)
        else:
            raise SyntaxError(f"Expected IDENTIFIER or NUMBER after operator")


def parse_condition(level):
    """
    CONDITION -> IDENTIFIER OPERATOR (IDENTIFIER | NUMBER)
    """
    node("Condition", level)
    match_type("IDENTIFIER", level + 1)
    match_type("OPERATOR",   level + 1)

    if cur()[1] == "IDENTIFIER":
        match_type("IDENTIFIER", level + 1)
    elif cur()[1] == "NUMBER":
        match_type("NUMBER", level + 1)
    else:
        raise SyntaxError(f"Expected IDENTIFIER or NUMBER in condition")


def parse_printf_args(level):
    """
    PRINTF_ARGS -> STRING (, (IDENTIFIER | NUMBER | STRING))*
    Consumes all arguments up to the closing ')'.
    Supports any valid C-style printf argument list.
    """
    node("PrintfArgs", level)
    match_type("STRING", level + 1)

    while pos < len(tokens) and cur()[0] != ")":
        if cur()[0] == ",":
            match_val(",", level + 1)
        elif cur()[1] == "IDENTIFIER":
            match_type("IDENTIFIER", level + 1)
        elif cur()[1] == "NUMBER":
            match_type("NUMBER", level + 1)
        elif cur()[1] == "STRING":
            match_type("STRING", level + 1)
        else:
            break


def parse_statement(level):
    """
    STATEMENT -> PRINTF_STMT | ASSIGN_STMT | INCREMENT_STMT
    """
    node("Statement", level)

    # ── printf ( PRINTF_ARGS ) ; ──────────────────────────────────────────────
    if cur()[0] == "printf":
        match_val("printf", level + 1)
        match_val("(",      level + 1)
        parse_printf_args(level + 1)
        match_val(")",      level + 1)
        match_val(";",      level + 1)

    # ── IDENTIFIER = EXPRESSION ;  or  IDENTIFIER ++ ; ───────────────────────
    elif cur()[1] == "IDENTIFIER":
        var_name = cur()[0]
        match_type("IDENTIFIER", level + 1)

        if cur()[1] == "INCREMENT":
            # INCREMENT_STMT -> IDENTIFIER ++ ;
            match_type("INCREMENT", level + 1)
            match_val(";", level + 1)
            node(f"Increment: {var_name}", level + 1)

        elif cur()[0] == "=":
            # ASSIGN_STMT -> IDENTIFIER = EXPRESSION ;
            match_val("=", level + 1)
            parse_expression(level + 1)
            match_val(";", level + 1)
            node(f"Assignment to: {var_name}", level + 1)

        else:
            raise SyntaxError(f"Expected '=' or '++' after identifier '{var_name}'")

    else:
        raise SyntaxError(f"Unexpected token '{cur()[0]}' in statement")


def parse_statement_list(level):
    """
    STATEMENT_LIST -> STATEMENT STATEMENT_LIST | ε
    """
    node("StatementList", level)

    while pos < len(tokens) and cur()[0] != "}":
        if cur()[0] == "printf" or cur()[1] == "IDENTIFIER":
            parse_statement(level + 1)
        else:
            break   # ε — nothing more to parse


def parse_S(level=0):
    """
    S -> while ( CONDITION ) { STATEMENT_LIST }
    """
    node("S (While Statement)", level)
    match_val("while", level + 1)
    match_val("(",     level + 1)
    parse_condition(level + 1)
    match_val(")",     level + 1)
    match_val("{",     level + 1)
    parse_statement_list(level + 1)
    match_val("}",     level + 1)


def syntax_analysis():
    """
    Entry point for Phase 2.
    Populates `tree_lines` and returns True on success.
    """
    global tokens, pos, tree_lines
    tokens     = lexeme_table
    pos        = 0
    tree_lines = []

    try:
        parse_S()
        if pos < len(tokens):
            print(f"  Warning: unprocessed tokens after parsing: {tokens[pos:]}")
        return True
    except SyntaxError as e:
        print(f"  Syntax Error: {e}")
        return False


# =============================================================================
# PHASE 3 — SEMANTIC ANALYZER
# =============================================================================

def semantic_analysis():

    results = []
    errors  = []

    # ── Pass 1 : collect defined variables ───────────────────────────────────
    defined = set()

    # The loop-condition variable is always considered pre-declared
    for j, (lex, tok) in enumerate(lexeme_table):
        if lex == "while":
            for k in range(j, min(j + 10, len(lexeme_table))):
                if lexeme_table[k][0] == "(":
                    if (k + 1 < len(lexeme_table) and
                            lexeme_table[k + 1][1] == "IDENTIFIER"):
                        loop_var = lexeme_table[k + 1][0]
                        defined.add(loop_var)
                        results.append(
                            f"OK - Loop variable '{loop_var}' declared in while condition"
                        )
                    break

    # Scan the body for assignments and increments
    i = 0
    while i < len(lexeme_table):
        lex, tok = lexeme_table[i]
        if tok == "IDENTIFIER":
            nxt = lexeme_table[i + 1] if i + 1 < len(lexeme_table) else ("", "")
            if nxt[0] == "=":
                defined.add(lex)
            elif nxt[1] == "INCREMENT":
                defined.add(lex)
        i += 1

    # ── Pass 2 : validate every identifier usage ─────────────────────────────
    i = 0
    while i < len(lexeme_table):
        lex, tok = lexeme_table[i]

        if tok == "IDENTIFIER":
            nxt = lexeme_table[i + 1] if i + 1 < len(lexeme_table) else ("", "")

            if nxt[0] == "=":
                # Left-hand side of assignment
                results.append(f"OK - Variable '{lex}' assigned")

            elif nxt[1] == "INCREMENT":
                # Increment  i++
                if lex in defined:
                    results.append(f"OK - Variable '{lex}' incremented (i++)")
                else:
                    errors.append(f"ERROR - Variable '{lex}' incremented before being defined")

            else:
                # Read usage (condition, expression, printf argument)
                if lex in defined:
                    results.append(f"OK - Variable '{lex}' used (read)")
                else:
                    errors.append(f"ERROR - Variable '{lex}' used before being defined")

        i += 1

    # ── Check: exactly one while statement ───────────────────────────────────
    while_count = sum(1 for lex, _ in lexeme_table if lex == "while")

    if while_count == 0:
        errors.append("ERROR - No while statement found in code")
    elif while_count > 1:
        errors.append(f"ERROR - {while_count} while statements found; only one expected")
    else:
        results.append("OK - Single while statement structure verified")

    # ── Condition type check ──────────────────────────────────────────────────
    for j, (lex, tok) in enumerate(lexeme_table):
        if lex == "while":
            for k in range(j, min(j + 10, len(lexeme_table))):
                if lexeme_table[k][0] == "(":
                    left  = lexeme_table[k + 1] if k + 1 < len(lexeme_table) else None
                    op    = lexeme_table[k + 2] if k + 2 < len(lexeme_table) else None
                    right = lexeme_table[k + 3] if k + 3 < len(lexeme_table) else None
                    if left and op and right:
                        if right[1] not in ("NUMBER", "IDENTIFIER"):
                            errors.append(
                                f"ERROR - Condition right operand '{right[0]}' "
                                f"is not a number or variable"
                            )
                        else:
                            results.append(
                                f"OK - Condition type check passed "
                                f"({left[0]} {op[0]} {right[0]})"
                            )
                    break

    return results, errors


# =============================================================================
# PHASE 4 — ASSEMBLY CODE GENERATOR
# =============================================================================

def generate_assembly():

    print("\nAssembly Code")
    print("----------------------")

    assembly = []

    # Extract while loop components
    var_name = None
    limit = None
    printf_msg = None
    increment_var = None

    for i, (lex, tok) in enumerate(lexeme_table):

        # while ( var < limit )
        if lex == "while":
            if i + 5 < len(lexeme_table):
                var_name = lexeme_table[i + 2][0]   # after "("
                limit    = lexeme_table[i + 4][0]   # after "<"

        # printf ( "message" )
        if lex == "printf":
            if i + 2 < len(lexeme_table) and lexeme_table[i + 2][1] == "STRING":
                printf_msg = lexeme_table[i + 2][0]

        # var ++
        if tok == "IDENTIFIER" and i + 1 < len(lexeme_table):
            if lexeme_table[i + 1][1] == "INCREMENT":
                increment_var = lex

    # Generate assembly only if we found a while loop
    if var_name and limit:
        assembly.append("    MOV AX, " + var_name + "        ; initialize counter")
        assembly.append("")
        assembly.append("START:")
        assembly.append("    CMP AX, " + limit + "          ; compare with limit")
        assembly.append("    JGE END                  ; exit if >= limit")
        assembly.append("")

        # Print actual message if found, else generic
        if printf_msg:
            assembly.append("    PRINT " + printf_msg + "     ; print format string")
            assembly.append("    PRINT_INT               ; print variable value")
        else:
            assembly.append("    PRINT_INT               ; print current value")

        assembly.append("")

        # Increment
        if increment_var:
            assembly.append("    INC AX                  ; " + increment_var + "++")
        else:
            assembly.append("    ADD AX, 1               ; increment by 1")

        assembly.append("    JMP START               ; repeat loop")
        assembly.append("")
        assembly.append("END:")
        assembly.append("    HLT                     ; halt program")

    else:
        assembly.append("    ; ERROR: No valid while loop found")
        assembly.append("    HLT                     ; halt")

    # Print assembly
    for line in assembly:
        print(line)

    # Save to file
    with open("assembly.txt", "w", encoding="utf-8") as f:
        for line in assembly:
            f.write(line + "\n")

    print("="*50)

    return assembly


# =============================================================================
# MAIN — run all four phases and write output files
# =============================================================================

def main():
    divider = "=" * 80
    section  = "-" * 40

    with open("complete_output.txt", "w", encoding="utf-8") as out_file:

        def out(text=""):
            print(text)
            out_file.write(text + "\n")

        # ── Header ────────────────────────────────────────────────────────────
        out(divider)
        out("CET313 - COMPILER PROJECT")
        out("WHILE Statement Compiler  |  Phases 1 - 4")
        out(divider)
        out()

        # ── PHASE 1 ───────────────────────────────────────────────────────────
        out("PHASE 1: LEXICAL ANALYSIS")
        out(section)

        if not lexical_analysis():
            out("Aborted: could not open code.txt")
            return

        out()
        out(f"{'Lexeme':<20} Token")
        out("-" * 35)
        for lexeme, token_type in lexeme_table:
            out(f"{lexeme:<20} {token_type}")
        out()

        # ── PHASE 2 ───────────────────────────────────────────────────────────
        out("PHASE 2: SYNTAX ANALYSIS  (LL Top-Down Parser — Left-Most Derivation)")
        out(section)
        out()
        out("Context-Free Grammar (CFG):")
        out("  S              -> while ( CONDITION ) { STATEMENT_LIST }")
        out("  CONDITION      -> IDENTIFIER OPERATOR (IDENTIFIER | NUMBER)")
        out("  STATEMENT_LIST -> STATEMENT STATEMENT_LIST | ε")
        out("  STATEMENT      -> PRINTF_STMT | ASSIGN_STMT | INCREMENT_STMT")
        out("  PRINTF_STMT    -> printf ( STRING (, (IDENTIFIER|NUMBER|STRING))* ) ;")
        out("  ASSIGN_STMT    -> IDENTIFIER = EXPRESSION ;")
        out("  INCREMENT_STMT -> IDENTIFIER ++ ;")
        out("  EXPRESSION     -> (IDENTIFIER|NUMBER) (OPERATOR (IDENTIFIER|NUMBER))?")
        out()

        ok = syntax_analysis()

        if ok:
            out("Syntax Tree:")
            out(section)
            for line in tree_lines:
                out(line)
            out()
            out("✓ Syntax analysis passed.")
        else:
            out("✗ Syntax analysis FAILED.")
        out()

        # ── PHASE 3 ───────────────────────────────────────────────────────────
        out("PHASE 3: SEMANTIC ANALYSIS")
        out(section)
        out()

        sem_results, sem_errors = semantic_analysis()

        for msg in sem_results:
            out(f"  {msg}")

        out()
        if sem_errors:
            out("ERRORS:")
            for err in sem_errors:
                out(f"  ✗ {err}")
        else:
            out("✓ All semantic checks passed.")
        out()

        # ── PHASE 4 ───────────────────────────────────────────────────────────
        generate_assembly()

        

    with open("lexeme_table.txt", "w", encoding="utf-8") as f:
        f.write(f"{'Lexeme':<20} Token\n")
        f.write("-" * 35 + "\n")
        for lex, tok in lexeme_table:
            f.write(f"{lex:<20} {tok}\n")

    with open("syntax_tree.txt", "w", encoding="utf-8") as f:
        f.write("Syntax Tree (LL Top-Down — LMD)\n")
        f.write("-" * 35 + "\n")
        for line in tree_lines:
            f.write(line + "\n")




if __name__ == "__main__":
    main()