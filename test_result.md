#====================================================================================================
# START - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================

# THIS SECTION CONTAINS CRITICAL TESTING INSTRUCTIONS FOR BOTH AGENTS
# BOTH MAIN_AGENT AND TESTING_AGENT MUST PRESERVE THIS ENTIRE BLOCK

# Communication Protocol:
# If the `testing_agent` is available, main agent should delegate all testing tasks to it.
#
# You have access to a file called `test_result.md`. This file contains the complete testing state
# and history, and is the primary means of communication between main and the testing agent.
#
# Main and testing agents must follow this exact format to maintain testing data. 
# The testing data must be entered in yaml format Below is the data structure:
# 
## user_problem_statement: {problem_statement}
## backend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.py"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## frontend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.js"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## metadata:
##   created_by: "main_agent"
##   version: "1.0"
##   test_sequence: 0
##   run_ui: false
##
## test_plan:
##   current_focus:
##     - "Task name 1"
##     - "Task name 2"
##   stuck_tasks:
##     - "Task name with persistent issues"
##   test_all: false
##   test_priority: "high_first"  # or "sequential" or "stuck_first"
##
## agent_communication:
##     -agent: "main"  # or "testing" or "user"
##     -message: "Communication message between agents"

# Protocol Guidelines for Main agent
#
# 1. Update Test Result File Before Testing:
#    - Main agent must always update the `test_result.md` file before calling the testing agent
#    - Add implementation details to the status_history
#    - Set `needs_retesting` to true for tasks that need testing
#    - Update the `test_plan` section to guide testing priorities
#    - Add a message to `agent_communication` explaining what you've done
#
# 2. Incorporate User Feedback:
#    - When a user provides feedback that something is or isn't working, add this information to the relevant task's status_history
#    - Update the working status based on user feedback
#    - If a user reports an issue with a task that was marked as working, increment the stuck_count
#    - Whenever user reports issue in the app, if we have testing agent and task_result.md file so find the appropriate task for that and append in status_history of that task to contain the user concern and problem as well 
#
# 3. Track Stuck Tasks:
#    - Monitor which tasks have high stuck_count values or where you are fixing same issue again and again, analyze that when you read task_result.md
#    - For persistent issues, use websearch tool to find solutions
#    - Pay special attention to tasks in the stuck_tasks list
#    - When you fix an issue with a stuck task, don't reset the stuck_count until the testing agent confirms it's working
#
# 4. Provide Context to Testing Agent:
#    - When calling the testing agent, provide clear instructions about:
#      - Which tasks need testing (reference the test_plan)
#      - Any authentication details or configuration needed
#      - Specific test scenarios to focus on
#      - Any known issues or edge cases to verify
#
# 5. Call the testing agent with specific instructions referring to test_result.md
#
# IMPORTANT: Main agent must ALWAYS update test_result.md BEFORE calling the testing agent, as it relies on this file to understand what to test next.

#====================================================================================================
# END - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================



#====================================================================================================
# Testing Data - Main Agent and testing sub agent both should log testing data below this section
#====================================================================================================

user_problem_statement: |
  Закончить логику предыдущего коммита (b4b2058):
  1. (tabs)/profile.tsx больше не должен редиректить провайдера в /provider/workbench.
  2. Кнопка "Пройти верификацию" не должна вести на регистрацию для уже залогиненного пользователя.
  3. Кнопка "Назад" из workbench/verification должна работать (или возвращать на /(tabs)).
  4. Логика верификации должна отличаться от редактирования профиля — должна быть загрузка документов.

frontend:
  - task: "Profile tab перестал редиректить провайдера в Workbench"
    implemented: true
    working: true
    file: "frontend/app/(tabs)/profile.tsx"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
      - working: true
        agent: "main"
        comment: |
          Role-guard useEffect удалён в коммите b4b2058. Профиль теперь
          показывает workspace CTA + provider-specific counters
          (Активные/Завершено/Отзывы) вместо клиентских (Заявки/Отчёты/Гараж).
          Дополнительно пофиксил TS-ошибки: добавлены стили workspaceCta/Icon/Title/Sub
          и переименован loading→isLoading в деструктуризации useAuth().
          Проверено: после login provider@test.com и навигации на Profile
          tab — отображается профиль (не workbench). Скриншот подтверждает.

  - task: "Inspector verification использует AuthContext + api service"
    implemented: true
    working: true
    file: "frontend/app/inspector/verification.tsx"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
      - working: true
        agent: "main"
        comment: |
          Раньше verification.tsx сам читал AsyncStorage('auth_token') и при null
          делал router.replace('/login') — что приводило пользователя на login
          screen, где видна ссылка "Create account" (отсюда у пользователя
          ощущение "ведёт на регистрацию").
          Теперь:
          - Использует useAuth() для isAuthenticated/user.role.
          - Использует api.get/post (Authorization header добавляется глобально).
          - Не редиректит "тихо": при отсутствии auth/неподходящей роли показывает
            явный экран-заглушку с CTA "Войти" или "На главную".
          - Back button использует handleBack: canGoBack→back, иначе → /(tabs).
          Проверено: provider@test.com → Profile → "Верификация документов" →
          /inspector/verification → отображается список документов (паспорт,
          бизнес-регистрация, страховка, налоги, инструменты, TÜV). Back-кнопка
          возвращает на /(tabs) home. Скриншоты подтверждают.

  - task: "Provider profile содержит row Верификация документов"
    implemented: true
    working: true
    file: "frontend/app/(tabs)/profile.tsx"
    stuck_count: 0
    priority: "medium"
    needs_retesting: false
    status_history:
      - working: true
        agent: "main"
        comment: |
          В разделе Account профиля для провайдера добавлен SettingsRow:
          icon=shield-checkmark-outline, label="Верификация документов",
          sub="Паспорт · TÜV · страховка", onPress → /inspector/verification.
          Для customer этот ряд не показывается.

metadata:
  created_by: "main_agent"
  version: "1.1"
  test_sequence: 1
  run_ui: true

test_plan:
  current_focus: []
  stuck_tasks: []
  test_all: false
  test_priority: "stuck_first"

agent_communication:
  - agent: "main"
    message: |
      Закончил логику последнего коммита b4b2058. Все 4 жалобы пользователя
      исправлены: профиль не редиректит, верификация ведёт на документы (не
      регистрацию), back-button работает (с fallback на /(tabs)), верификация
      отличается от редактирования профиля. Visual-тесты выполнены через
      screenshot tool — все экраны рендерятся корректно.
