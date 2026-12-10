"""Short files with the sections a correct outline finds in them.

They are strings, not files, so the formatter cannot move their lines. The comment beside a line
is its line number.
"""

from orgsight.ingestion.chunk import LineRange

PYTHON = (
    "import os\n"  # 1
    "\n"
    "# Retries because the API is flaky.\n"  # 3
    "@retry\n"
    "def fetch():\n"
    "    return 1\n"  # 6
    "\n"
    "\n"
    "class Client:\n"  # 9
    "    def get(self):\n"
    "        return fetch()\n"  # 11
    "\n"
    "\n"
    "async def later():\n"  # 14
    "    return 2\n"  # 15
    "\n"
    'if __name__ == "__main__":\n'
    "    fetch()\n"  # 18
)
PYTHON_SECTIONS = [LineRange(3, 6), LineRange(9, 11), LineRange(14, 15)]

GO = (
    "package main\n"  # 1
    "\n"
    "const limit = 3\n"
    "\n"
    "// Server holds the port.\n"  # 5
    "type Server struct {\n"
    "\tport int\n"
    "}\n"  # 8
    "\n"
    "// Start opens the port.\n"  # 10
    "func (s *Server) Start() {\n"
    "}\n"  # 12
    "\n"
    "var started = false\n"
    "\n"
    "func main() {\n"  # 16
    "}\n"  # 17
)
GO_SECTIONS = [LineRange(5, 8), LineRange(10, 12), LineRange(16, 17)]

JAVASCRIPT = (
    'import React from "react";\n'  # 1
    "\n"
    "const limit = 3;\n"
    "\n"
    "/** Adds two numbers. */\n"  # 5
    "function add(a, b) {\n"
    "  return a + b;\n"
    "}\n"  # 8
    "\n"
    "class Counter {\n"  # 10
    "  increment() {}\n"
    "}\n"  # 12
    "\n"
    "const App = () => {\n"  # 14
    "  return <div>{limit}</div>;\n"
    "};\n"  # 16
    "\n"
    "export const double = (n) => n * 2;\n"  # 18
    "\n"
    "export default App;\n"  # 20
)
JAVASCRIPT_SECTIONS = [LineRange(5, 8), LineRange(10, 12), LineRange(14, 16), LineRange(18, 18)]

TYPESCRIPT = (
    "interface User {\n"  # 1
    "  id: Id;\n"
    "}\n"  # 3
    "\n"
    "type Id = string;\n"  # 5
    "\n"
    "enum Role {\n"  # 7
    "  Admin,\n"
    "}\n"  # 9
    "\n"
    "export function greet(user: User): string {\n"  # 11
    "  return user.id;\n"
    "}\n"  # 13
    "\n"
    "@Injectable()\n"  # 15
    "export class UserService {}\n"  # 16
    "\n"
    "abstract class Shape {\n"  # 18
    "  abstract area(): number;\n"
    "}\n"  # 20
)
TYPESCRIPT_SECTIONS = [
    LineRange(1, 3),
    LineRange(5, 5),
    LineRange(7, 9),
    LineRange(11, 13),
    LineRange(15, 16),
    LineRange(18, 20),
]

MARKDOWN = (
    "Intro line.\n"  # 1
    "\n"
    "# Title\n"  # 3
    "\n"
    "About.\n"
    "\n"
    "## Install\n"  # 7
    "\n"
    "### With uv\n"  # 9
    "\n"
    "Run it.\n"
    "\n"
    "## Use\n"  # 13
    "\n"
    "Ask.\n"  # 15
)
MARKDOWN_SECTIONS = [LineRange(3, 6), LineRange(7, 12), LineRange(13, 15)]
