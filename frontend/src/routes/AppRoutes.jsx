import { Route, Routes } from 'react-router'
import { About } from '../pages/About'
import { Home } from '../pages/Home'
import { Login } from '../pages/Login'
import { NotFound } from '../pages/NotFound'
import { Profile } from '../pages/Profile'
import { Goals, NewGoal } from '../pages/Goals'
import { GoalDetail } from '../pages/GoalDetail'
import { Register } from '../pages/Register'
import { Feed } from '../pages/Feed'
import { PublicGoalDetail } from '../pages/PublicGoalDetail'
import { PublicProfile } from '../pages/PublicProfile'
import { DesignSystem } from '../pages/DesignSystem'
import { ActivateAccount, ForgotPassword, ResendActivation, ResetPassword } from '../pages/AccountLinks'

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Login />} />
      <Route path="/cadastro" element={<Register />} />
      <Route path="/ativar-conta/:uid/:token" element={<ActivateAccount />} />
      <Route path="/reenviar-ativacao" element={<ResendActivation />} />
      <Route path="/recuperar-senha" element={<ForgotPassword />} />
      <Route path="/redefinir-senha/:uid/:token" element={<ResetPassword />} />
      <Route path="/perfil" element={<Profile />} />
      <Route path="/p/:username" element={<PublicProfile />} />
      <Route path="/metas" element={<Goals />} />
      <Route path="/metas/nova" element={<NewGoal />} />
      <Route path="/metas/:goalId" element={<GoalDetail />} />
      <Route path="/feed" element={<Feed />} />
      <Route path="/feed/:goalId" element={<PublicGoalDetail />} />
      <Route path="/design-system" element={<DesignSystem />} />
      <Route path="/about" element={<About />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}
