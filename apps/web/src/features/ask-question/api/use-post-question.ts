import { useMutation, useQueryClient } from '@tanstack/react-query';
import { countDeliveredQuestion } from '@/entities/question';
import type { AskQuestionHandler } from '../model/question-draft';
import { postQuestion } from './post-question';

export const usePostQuestion = (): AskQuestionHandler => {
  const queryClient = useQueryClient();
  const { mutateAsync } = useMutation({
    mutationFn: postQuestion,
    onSuccess: () => {
      countDeliveredQuestion(queryClient);
    },
  });
  return mutateAsync;
};
